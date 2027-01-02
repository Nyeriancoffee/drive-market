"""HTTP integration tests; no real payments, credentials or production data."""
import base64
import http.client
import json
import os
from contextlib import closing
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import server


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patch = patch.multiple(server, DATA_DIR=root, UPLOADS=root / "uploads", DATABASE=root / "marketplace.sqlite3")
        self.patch.start()
        self.env = patch.dict(os.environ, {"ADMIN_USERNAME": "test-admin", "ADMIN_PASSWORD": "test-only-password-1234", "MARKETPLACE_BACKEND": "sqlite", "RENDER": "", "RESEND_API_KEY": "", "MAIL_FROM": ""})
        self.env.start()
        with patch.object(server.logging, 'basicConfig'):
            server.initialize()
            server.initialize()  # idempotent migration
        self.http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.MarketplaceHandler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        self.env.stop()
        self.patch.stop()
        self.temp.cleanup()

    def request(self, method, path, body=None, cookie=None, headers=None):
        headers = dict(headers or {})
        if cookie:
            headers["Cookie"] = cookie
        if isinstance(body, dict):
            headers["Content-Type"] = "application/json"
            body = json.dumps(body)
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_port, timeout=10)
        try:
            conn.request(method, path, body, headers)
            response = conn.getresponse()
            raw = response.read()
            return response.status, json.loads(raw), response.getheader("Set-Cookie")
        finally:
            conn.close()

    def register(self, email, category="Dealership"):
        status, data, cookie = self.request("POST", "/api/account/register", {
            "email": email, "password": "test-only-customer-password", "name": "Demo Customer",
            "category": category, "organization": "Demo Business"
        })
        self.assertEqual(status, 201, data)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("password_hash", data)
        return data, cookie.split(";")[0]

    def test_admin_management(self):
        account, cookie = self.register("manage@example.org")
        path = "/api/admin/customers/" + account["id"]
        auth = {"Authorization":"Basic "+base64.b64encode(b"test-admin:test-only-password-1234").decode()}
        def change(action, **data):
            return self.request("PATCH", path, dict(action=action, **data), headers=auth)[0]
        self.assertEqual(self.request("PATCH",path,{"action":"suspend"},cookie)[0],401)
        self.assertEqual(change("edit", name="New Name", organization="Shop",category="Dealership"),200)
        self.assertEqual(self.request("GET","/api/account/me",cookie=cookie)[1]["name"],"New Name")
        self.assertEqual(change("edit", name="New Name", organization="Shop",category="Admin"),400)
        status, item, _ = self.upload(cookie, account["email"], "Dealership")
        self.assertEqual(status,201)
        confirm = {"confirm":account["email"]}
        self.assertEqual(self.request("DELETE",path,confirm,headers=auth)[0],409)
        self.assertEqual(change("suspend"),200)
        self.assertEqual(self.request("GET","/api/account/me",cookie=cookie)[0],401)
        self.assertEqual(self.request("GET","/api/listings")[1],[])
        login = {"email":account["email"],"password":"test-only-customer-password"}
        self.assertEqual(self.request("POST","/api/account/login",login)[0],403)
        self.assertEqual(change("reactivate"),200)
        self.assertEqual(len(self.request("GET","/api/listings")[1]),1)
        self.assertEqual(self.request("POST","/api/account/login",login)[0],200)
        self.assertEqual(self.request("DELETE","/api/admin/listings/"+item["id"],headers=auth)[0],200)
        self.assertEqual(self.request("DELETE",path,{},headers=auth)[0],400)
        self.assertEqual(self.request("DELETE",path,confirm,headers=auth)[0],200)
        self.assertEqual(self.request("POST","/api/account/login",login)[0],401)

    def test_recovery(self):
        account,cookie = self.register("demo@example.org")
        body = dict(email=account["email"],code=account["recovery"],password="new-password-for-test")
        status,updated,_ = self.request("POST","/api/account/reset",body)
        self.assertEqual(status,200)
        self.assertNotEqual(account["recovery"],updated["recovery"])
        self.assertEqual(self.request("GET","/api/account/me",cookie=cookie)[0],401)
        self.assertEqual(self.request("POST","/api/account/reset",body)[0],400)
        self.assertEqual(self.request("POST","/api/account/login",body)[0],200)

    def test_mail(self):
        with patch.dict(os.environ,{"RESEND_API_KEY":"dummy","MAIL_FROM":"test@example.org"}), patch("accounts.send_code") as mail:
            body=dict(email="test@example.org",name="Test User",password="test-password-only",category="Buyer")
            self.assertEqual(self.request("POST","/api/account/register",body)[0],400)
            for purpose,status in (("register",201),("reset",200)):
                self.assertEqual(self.request("POST","/api/account/code",dict(email=body["email"],purpose=purpose))[0],200)
                body["code"]=mail.call_args.args[1]
                self.assertEqual(self.request("POST","/api/account/"+purpose,body)[0],status)

    def upload(self, cookie, email, category, account_required=True, payment=None, submission=None):
        fields = {"kind": "parts", "year": "2020", "make": "Toyota", "model": "Harrier",
                  "price": "5000", "location": "Nairobi", "condition": "New", "description": "Test part",
                  "seller_type": category, "seller_name": "Demo", "seller_phone": "0712345678",
                  "seller_email": email, "owner_token": "x"*40}
        if payment:
            fields.update(kind="cars", payment_reference=payment)
        if submission:
            fields.update(kind="cars", use_allowance="true", submission_id=submission)
        if account_required:
            fields["account_required"] = "true"
        boundary = "test-boundary"
        parts = []
        for name, value in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        # A minimal signature-valid test-only PNG; never public.
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="images"; filename="test.png"\r\nContent-Type: image/png\r\n\r\n'.encode()
                     + b"\x89PNG\r\n\x1a\n" + b"test\r\n")
        parts.append(f'--{boundary}--\r\n'.encode())
        return self.request("POST", "/api/listings", b"".join(parts), cookie, {"Content-Type": f"multipart/form-data; boundary={boundary}"})

    def test_account_lifecycle_and_isolation(self):
        dealer, first = self.register("dealer@example.test")
        _, second = self.register("other@example.test", "Parts seller")
        _, buyer = self.register("buyer@example.test", "Buyer")
        self.assertEqual(self.request("GET", "/api/account/me")[0], 401)
        self.assertEqual(self.request("GET", "/api/account/me", cookie=first)[1]["category"], "Dealership")
        self.assertEqual(self.request("POST", "/api/account/register", {"name":"Fake admin","category":"Administrator","email":"admin@example.test","password":"test-only-customer-password"})[0], 400)
        self.assertEqual(self.upload(first, dealer["email"], "Broker / agent")[0], 403)
        self.assertEqual(self.upload(buyer, "buyer@example.test", "Dealership")[0], 403)
        self.assertEqual(self.upload(None, dealer["email"], "Dealership")[0], 401)
        status, item, _ = self.upload(first, dealer["email"], "Dealership")
        self.assertEqual(status, 201, item)
        path = "/api/listings/" + item["id"]
        self.assertEqual(len(self.request("GET", "/api/account/listings", cookie=first)[1]), 1)
        self.assertEqual(self.request("GET", "/api/account/listings", cookie=second)[1], [])
        self.assertEqual(self.request("DELETE", path, cookie=second)[0], 403)
        self.assertEqual(self.request("DELETE", path, headers={"X-Listing-Owner-Token": "x"*40})[0], 403)
        self.assertEqual(self.request("GET", "/api/admin/customers", cookie=first)[0], 401)
        basic = base64.b64encode(b"test-admin:test-only-password-1234").decode()
        status, customers, _ = self.request("GET", "/api/admin/customers", headers={"Authorization": "Basic " + basic})
        self.assertEqual(status, 200)
        self.assertEqual(len(customers), 3)
        self.assertFalse(any("password_hash" in row for row in customers))
        self.assertEqual(self.request("POST", "/api/account/logout", {}, first, {"Origin": "https://unrelated.test"})[0], 403)
        self.assertEqual(self.request("POST", "/api/account/logout", {}, first)[0], 200)
        self.assertEqual(self.request("GET", "/api/account/me", cookie=first)[0], 401)
        self.assertEqual(self.request("POST", "/api/account/login", {"email":dealer["email"],"password":"wrong"})[0], 401)
        status, _, new_cookie = self.request("POST", "/api/account/login", {"email":dealer["email"],"password":"test-only-customer-password"})
        self.assertEqual(status, 200)
        self.assertEqual(self.request("DELETE", path, cookie=new_cookie.split(";")[0])[0], 200)
        with closing(sqlite3.connect(server.DATABASE)) as db:
            stored = db.execute("SELECT password_hash FROM customers WHERE id=?", (dealer["id"],)).fetchone()[0]
            self.assertNotIn("test-only-customer-password", stored)
            self.assertEqual(len(stored.split(":")), 2)

    def test_simulated_checkout(self):
        account, cookie = self.register("testpay@example.test")
        body = dict(email=account["email"], seller_type="Dealership", plan="starter-weekly",
                    payment_method="M-Pesa", phone="0710000000", request_id="a"*32)
        path = "/api/listing-payments/initialize"
        with patch.dict(os.environ, {"PAYSTACK_SECRET_KEY":"sk_test_mock"}), patch.object(
                server.MarketplaceHandler, "paystack_request") as provider:
            provider.side_effect = server.PaymentRejected("Rejected")
            self.assertEqual(self.request("POST", path, body, cookie)[1]["status"], "failed")
            self.assertEqual(self.request("POST", path, body, cookie)[0], 409)
            provider.assert_called_once()
            self.assertEqual(provider.call_args.args[1]["mobile_money"]["phone"], "+254710000000")
            self.assertTrue(provider.call_args.args[1]["email"].endswith("@example.com"))
            provider.side_effect = None
            body["request_id"] = "b"*32
            provider.return_value = {"status": True}
            ref = self.request("POST", path, body, cookie)[1]["reference"]
            provider.return_value = {"status": True, "data": dict(reference=ref, status="success", currency="KES", amount=75000)}
            self.assertEqual(self.request("GET", "/api/listing-payments/verify?reference="+ref)[1]["status"], "paid")
            for expected in (201, 402):
                self.assertEqual(self.upload(cookie, account["email"], "Dealership", payment=ref)[0], expected)

    def test_capacity_and_expiry(self):
        from concurrent.futures import ThreadPoolExecutor
        import allowances
        account, cookie = self.register("limit@example.org")
        other, second = self.register("other@example.org")
        start = allowances.now()
        expiry = allowances.end("starter-weekly", start)
        with server.connect_db() as db:
            db.execute("""INSERT INTO listing_payments
                (reference,email,seller_type,plan,amount_kes,status,created_at,verified_at,customer_id,expires_at)
                VALUES (?,?,?, 'starter-weekly',750,'paid',?,?,?,?)""",
                ("plan1",account["email"],"Dealership",start,start,account["id"],expiry))
        def save(i):
            return self.upload(cookie,account["email"],"Dealership",submission=f"{i:032x}")
        def left():
            return self.request("GET","/api/account/allowance",cookie=cookie)[1]["remaining"]
        self.assertEqual(self.upload(second,other["email"],"Dealership",submission="a"*32)[0],409)
        self.assertEqual(left(),10)
        with self.assertLogs(level="ERROR"), patch.object(server, "listing_from_row", side_effect=RuntimeError("rollback")):
            self.assertEqual(save(0)[0],500)
        self.assertEqual(left(),10)
        first = save(1)
        self.assertEqual(first[0],201)
        self.assertEqual(save(1)[1]["id"],first[1]["id"])
        self.assertEqual(left(),9)
        self.assertEqual(self.request("DELETE","/api/listings/"+first[1]["id"],cookie=cookie)[0],200)
        self.assertEqual(left(),9)
        self.assertEqual(save(1)[0],409)
        for i in range(2,10):
            self.assertEqual(save(i)[1]["expiresAt"],expiry)
        self.assertEqual(left(),1)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(x[0] for x in pool.map(save,[10,11])),[201,409])
        self.assertEqual(left(),0)
        self.assertEqual(save(12)[0],409)
        self.assertEqual(len(self.request("GET","/api/listings")[1]),9)
        with patch.object(allowances,"now",return_value=expiry):
            self.assertEqual(self.request("GET","/api/listings")[1],[])
            self.assertTrue(all(i["status"]=="expired" for i in self.request("GET","/api/account/listings",cookie=cookie)[1]))

    def test_reserved_test_account(self):
        account, cookie = self.register("qa@example.test")
        with patch.dict(os.environ, {"PAYSTACK_SECRET_KEY": ""}):
            status, data, _ = self.request("POST", "/api/listing-payments/initialize",
                                          {"email": account["email"]}, cookie)
            self.assertEqual(status, 403)
            self.assertIn("test mode", data["error"])
        self.assertEqual(self.upload(cookie, account["email"], "Dealership")[0], 201)
        self.assertEqual(self.request("GET", "/api/listings")[1], [])
        self.assertEqual(self.request("GET", "/api/account/listings", cookie=cookie)[1][0]["status"], "hidden")

    def test_legacy_guest_listing(self):
        status, item, _ = self.upload(None, "guest@example.test", "Private owner", False)
        self.assertEqual(status, 201, item)
        path = "/api/listings/" + item["id"]
        self.assertEqual(self.request("DELETE", path, headers={"X-Listing-Owner-Token":"x"*40})[0], 200)


if __name__ == "__main__":
    unittest.main()
