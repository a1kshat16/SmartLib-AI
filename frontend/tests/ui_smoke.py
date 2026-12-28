"""Browser smoke tests of the production frontend using explicit mocked API fixtures.

Run after npm run build: python frontend/tests/ui_smoke.py
Requires playwright and a local Chromium. Set CHROMIUM_PATH if necessary.
This test does not claim actual PostgreSQL, SMTP, or AI-provider integration.
"""
import json
import mimetypes
import os
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / "dist"
ORIGIN = os.environ.get("SMARTLIB_TEST_ORIGIN", "https://smartlib.test")
SCREENSHOTS = Path(tempfile.gettempdir())
BOOK = {"id": "book-1", "title": "Introduction to Python Programming", "authors": ["Demo author"],
        "language": "English", "university_id": "uni-1", "available_copies": 3, "total_copies": 3}
ADMIN = {"id": "admin", "username": "smartlib_admin", "full_name": "SmartLib Administrator",
         "email": "admin@example.com", "university_id": "uni-1", "roles": ["super_admin"],
         "permissions": ["analytics.read", "report.export", "book.read", "book.create", "book.update", "book.delete",
          "user.read", "user.manage", "inventory.manage", "loan.manage", "reservation.manage", "university.manage",
          "fine.manage", "system.manage", "ai.chat"], "is_verified": True}
STUDENT = {**ADMIN, "id": "student", "username": "demo_student", "full_name": "Demo Student",
           "roles": ["student"], "permissions": ["book.read", "loan.read", "ai.chat", "reservation.create"]}
LIBRARIAN = {**ADMIN, "id":"librarian-1", "username":"demo_librarian", "full_name":"Demo Librarian",
             "email":"librarian@example.com", "roles":["librarian"],
             "permissions":["analytics.read","report.export","book.read","book.create","book.update",
                 "user.read","inventory.manage","loan.manage","reservation.manage","fine.manage","ai.chat"]}
DOCUMENT = {"id": "scan-one", "title": "Saved scan", "pages": 1, "visibility": "private",
            "mime_type": "image/jpeg", "filename": "scan.jpg"}
ANALYSIS = {"summary": "A page-specific example summary", "key_points": ["One source page"],
            "questions": [{"question":"What is the topic?", "answer":"The scanned page."}],
            "extracted_text":"Example extracted page.", "warning":"","model":"mock-model"}

def listing(items):
    return {"items": items, "total": len(items), "page":1,"total_pages":1}

with sync_playwright() as p:
    options = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if os.environ.get("CHROMIUM_PATH"):
        options["executable_path"] = os.environ["CHROMIUM_PATH"]
        options["args"] += ["--single-process", "--no-zygote", "--disable-gpu"]
    browser = p.chromium.launch(**options)
    page = browser.new_page(viewport={"width":1440,"height":900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    state = {"user": STUDENT, "documents": [], "questions":[], "registration":None, "study_requests":[], "recommendation_requests":[], "members":[ADMIN, STUDENT], "remove_calls":0, "block_remove":True, "report_requests":[], "issue_payload":None}
    def route(r):
        path = urlparse(r.request.url).path
        if not path.startswith("/api/v1/"):
            target = ROOT / path.lstrip("/")
            if not target.is_file():
                target = ROOT / "index.html"
            r.fulfill(path=str(target), content_type=mimetypes.guess_type(target)[0] or "application/octet-stream")
            return
        method = r.request.method
        endpoint = path.removeprefix("/api/v1")
        if endpoint == "/auth/login":
            payload = r.request.post_data_json
            state["user"] = ADMIN if payload["identifier"]=="smartlib_admin" else LIBRARIAN if payload["identifier"]=="demo_librarian" else STUDENT
            data={"otp_required":True,"challenge_id":"mock-challenge","expires_in":300}
        elif endpoint == "/auth/login-otp":
            if r.request.post_data_json["code"] != "123456":
                r.fulfill(status=400,content_type="application/json",body=json.dumps({"detail":"Incorrect verification code."}))
                return
            data={"access_token":"mock-access","refresh_token":"mock-refresh","user":state["user"]}
        elif endpoint == "/auth/register":
            state["registration"]=r.request.post_data_json
            data={"message":"Check your email for a registration link."}
        elif endpoint == "/auth/verify-registration":
            data={"message":"Student account created and email verified. Sign in to receive your OTP."}
        elif endpoint == "/auth/me": data=state["user"]
        elif endpoint == "/auth/logout": data={"message":"Logged out"}
        elif endpoint == "/universities":
            data=listing([{"id":"uni-1","name":"Demo University"}])
        elif endpoint == "/users" and method == "GET":
            role=parse_qs(urlparse(r.request.url).query).get("role",[""])[0]
            data=listing([m for m in state["members"] if not role or role in m["roles"]])
        elif endpoint == "/users" and method == "POST":
            assert state["user"]["roles"] == ["super_admin"]
            payload=r.request.post_data_json
            assert payload["role"] == "librarian" and payload["university_id"]=="uni-1"
            state["members"].append(LIBRARIAN)
            data=LIBRARIAN
        elif endpoint == "/users/student" and method == "DELETE":
            state["remove_calls"] += 1
            if state["block_remove"]:
                r.fulfill(status=409, content_type="application/json", body=json.dumps({"detail":"Return or settle all active loans before removing this member."}))
                return
            state["members"] = [ADMIN]
            r.fulfill(status=204, body="")
            return
        elif endpoint == "/portal/admin-overview":
            data={"books":10,"copies":30,"members":2,"active_loans":3,"overdue":1,"reservations":2,"unpaid_fines":1,"ai_answers":4,"smtp_enabled":True}
        elif endpoint == "/portal/admin-analytics":
            params = parse_qs(urlparse(r.request.url).query)
            start, end = params["start"][0], params["end"][0]
            state["report_requests"].append(params)
            data={"start":start,"end":end,"timezone":"UTC","generated_at":end+"T12:00:00Z","scope":"All libraries",
                  "activity":{"issued":3,"returned":2,"reservations":4,"unique_borrowers":2,"student_borrowers":2,"new_students":1},
                  "snapshot":{"active_loans":3,"overdue_loans":1,"waiting_reservations":2,"active_students":1},
                  "daily":[{"date":start,"issued":3,"returned":2,"reservations":4}],
                  "top_borrowed":[{"id":"book-1","title":BOOK["title"],"isbn":"9781234567897","count":3}],
                  "top_reserved":[],"collected":[{"currency":"INR","amount":"20.00","payments":1}],
                  "outstanding":[{"currency":"INR","amount":"15.00"}],"inventory":[{"status":"available","count":2}]}
        elif endpoint.startswith("/portal/admin-analytics/export/"):
            ext=endpoint.rsplit("/",1)[-1]
            r.fulfill(status=200,content_type="application/pdf" if ext=="pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", body=b"mock download")
            return
        elif endpoint == "/labels/resolve":
            assert parse_qs(urlparse(r.request.url).query)["payload"] == ["smartlib:copy:11111111-1111-4111-8111-111111111111"]
            data={"id":"11111111-1111-4111-8111-111111111111"}
        elif endpoint == "/loans/issue":
            state["issue_payload"]=r.request.post_data_json
            data={"id":"loan-1","status":"active"}

        elif endpoint == "/search/books": data=listing([BOOK]*1)
        elif endpoint == "/portal/my-loans": data=[]
        elif endpoint == "/learning/documents": data=state["documents"]
        elif endpoint == "/learning/config": data={"provider":"ollama","model":"mock-model","cloud_allowed":False}
        elif endpoint == "/learning/sessions": data=[]
        elif endpoint == "/learning/scan":
            state["documents"]=[DOCUMENT]
            data={"document":DOCUMENT,"analysis":ANALYSIS}
        elif endpoint == "/learning/study":
            payload=r.request.post_data_json
            state["study_requests"].append(payload)
            source=[{"number":1,"title":"Saved scan","page":1,"excerpt":"Example extracted page."}] if payload.get("document_id") else []
            source_number=1 if source else None
            items={
                "quiz":[{"question":"What is the topic?", "options":["The scanned page","Other page","A different book","No source"],"correct_index":0,"explanation":"It is described on this page.","source_number":source_number}],
                "flashcards":[{"front":"Recall the main topic", "back":"Answer from the page.","source_number":source_number}],
                "notes":[{"text":"Example key definition.","source_number":source_number}]
            }[payload["mode"]]
            data={"mode":payload["mode"],"items":items,"summary":"Revision summary from the page.","warning":"","coverage_warning":"","document_title":"Saved scan" if source else None,"page":payload.get("page"),"focus":payload["focus"],"language":payload["language"],"difficulty":payload["difficulty"],"model":"mock-model","sources":source}
        elif endpoint == "/learning/recommendations":
            state["recommendation_requests"].append(r.request.post_data_json)
            data={"items":[{**BOOK,"reason":"Matches your chosen topic."}],"ranked_by":"ai","warning":"","model":"mock-model"}
        elif endpoint == "/learning/ask":
            state["questions"].append(r.request.post_data_json)
            data={"session_id":"session-1","answer":"A grounded mock answer.","model":"mock-model","sources":[{"number":1,"title":"Saved scan","page":1,"excerpt":"Example extracted page."}]}
        else: data=listing([])
        r.fulfill(status=200,content_type="application/json",body=json.dumps(data))
    page.route(ORIGIN+"/**",route)
    page.goto(ORIGIN+"/")
    page.get_by_role("heading",name="Your library. Your next discovery.").wait_for()
    page.get_by_role("link",name="Create student account",exact=True).click()
    page.get_by_label("Full name",exact=True).fill("New Student")
    page.get_by_label("Username",exact=True).fill("new_student")
    page.get_by_label("Email address",exact=True).fill("new@example.com")
    page.get_by_label("Password (12+ characters)",exact=True).fill("example-password")
    page.get_by_label("Confirm password",exact=True).fill("example-password")
    page.get_by_role("button",name="Create student account").click()
    page.get_by_text("Check your email for a registration link.").wait_for()
    assert set(state["registration"]) == {"full_name","username","email","password"}
    page.goto(ORIGIN+"/verify-registration#token=fixture-confirmation")
    page.get_by_role("button",name="Confirm and create account").click()
    page.get_by_text("Student account created and email verified. Sign in to receive your OTP.").wait_for()
    page.get_by_role("link",name="Back to sign in").click()
    page.get_by_label("Username or email").fill("smartlib_admin")
    page.get_by_label("Password",exact=True).fill("example-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.get_by_role("heading",name="Check your email").wait_for()
    assert page.evaluate("sessionStorage.getItem('smartlib-session-v2')") is None
    page.get_by_label("Verification code").fill("123456")
    page.get_by_role("button",name="Verify and sign in").click()
    page.get_by_role("heading",name="Welcome, SmartLib").wait_for()
    page.get_by_text("Physical copies",exact=True).wait_for()
    page.screenshot(path=str(SCREENSHOTS / "smartlib-admin.png"))
    page.get_by_role("link",name="Reports & analytics").click()
    page.get_by_role("heading",name="Daily circulation").wait_for()
    page.get_by_text(BOOK["title"],exact=True).wait_for()
    page.get_by_role("button",name="Last 7 days").click()
    page.get_by_role("heading",name="Daily circulation").wait_for()
    assert len(state["report_requests"]) >= 2
    with page.expect_download() as download_info:
        page.get_by_role("button",name="Excel",exact=True).click()
    assert download_info.value.suggested_filename.endswith(".xlsx")
    with page.expect_download() as download_info:
        page.get_by_role("button",name="PDF",exact=True).click()
    assert download_info.value.suggested_filename.endswith(".pdf")
    page.screenshot(path=str(SCREENSHOTS / "smartlib-admin-reports.png"),full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path=str(SCREENSHOTS / "smartlib-admin-reports-mobile.png"),full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
    page.set_viewport_size({"width":1440,"height":900})
    page.get_by_role("link",name="Circulation",exact=True).click()
    page.get_by_role("button",name="Create",exact=True).click()
    page.get_by_label("Member",exact=True).select_option("student")
    page.get_by_label("Identifier type").select_option("qr")
    page.get_by_label("Accession, barcode or scanned QR text").fill("smartlib:copy:11111111-1111-4111-8111-111111111111")
    page.get_by_role("button",name="Confirm",exact=True).click()
    page.get_by_role("dialog").wait_for(state="detached")
    assert state["issue_payload"] == {"user_id":"student","book_copy_id":"11111111-1111-4111-8111-111111111111"}
    page.get_by_role("link",name="Members",exact=True).click()
    page.get_by_text("demo_student",exact=True).wait_for()
    assert page.get_by_role("button",name="Remove member",exact=True).count() == 1, "Admin must have no remove action"
    page.get_by_role("button",name="Remove member",exact=True).click()
    page.get_by_text("Remove Demo Student (@demo_student)?",exact=False).wait_for()
    page.get_by_role("button",name="Cancel",exact=True).click()
    assert state["remove_calls"] == 0
    page.get_by_role("button",name="Remove member",exact=True).click()
    page.get_by_role("button",name="Remove member",exact=True).last.click()
    page.get_by_text("Return or settle all active loans before removing this member.").wait_for()
    assert state["remove_calls"] == 1 and len(state["members"]) == 2
    state["block_remove"] = False
    page.get_by_role("button",name="Remove member",exact=True).last.click()
    page.get_by_text("Member removed. Their sign-in access is disabled.").wait_for()
    page.get_by_text("demo_student",exact=True).wait_for(state="detached")
    assert state["remove_calls"] == 2 and len(state["members"]) == 1
    # Restore mock data only so subsequent unrelated student smoke tests can run.
    state["members"] = [ADMIN, STUDENT]
    page.get_by_role("link",name="Librarians",exact=True).click()
    page.get_by_role("button",name="Create",exact=True).click()
    page.get_by_label("University",exact=True).select_option("uni-1")
    page.get_by_label("Full name",exact=True).fill("Demo Librarian")
    page.get_by_label("Username",exact=True).fill("demo_librarian")
    page.get_by_label("Email",exact=True).fill("librarian@example.com")
    page.get_by_label("Temporary password (12+ characters)",exact=True).fill("example-password")
    page.get_by_role("button",name="Confirm",exact=True).click()
    page.get_by_text("demo_librarian",exact=True).wait_for()
    page.get_by_role("button",name="Sign out").last.click()
    page.get_by_role("heading",name="Welcome to your library").wait_for()
    page.get_by_label("Username or email").fill("demo_librarian")
    page.get_by_label("Password",exact=True).fill("example-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.get_by_label("Verification code").fill("123456")
    page.get_by_role("button",name="Verify and sign in").click()
    page.wait_for_url(ORIGIN+"/librarian")
    page.get_by_text("LIBRARIAN WORKSPACE",exact=True).wait_for()
    assert page.get_by_role("link",name="Librarians",exact=True).count()==0
    assert page.get_by_role("link",name="Email centre",exact=True).count()==0
    assert page.get_by_role("link",name="Policies",exact=True).count()==0
    page.get_by_role("link",name="Members",exact=True).click()
    page.get_by_text("demo_student",exact=True).wait_for()
    assert page.get_by_role("button",name="Create",exact=True).count()==0
    assert page.get_by_role("button",name="Remove member",exact=True).count()==0
    page.goto(ORIGIN+"/admin")
    page.wait_for_url(ORIGIN+"/librarian")
    page.screenshot(path=str(SCREENSHOTS / "smartlib-librarian.png"))
    page.get_by_role("button",name="Sign out").last.click()
    page.get_by_role("heading",name="Welcome to your library").wait_for()
    page.get_by_label("Username or email").fill("demo_student")
    page.get_by_label("Password",exact=True).fill("example-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.get_by_role("heading",name="Check your email").wait_for()
    assert page.evaluate("sessionStorage.getItem('smartlib-session-v2')") is None
    page.get_by_label("Verification code").fill("123456")
    page.get_by_role("button",name="Verify and sign in").click()
    page.get_by_role("heading",name="Welcome back, Demo.").wait_for()
    page.get_by_text(BOOK["title"],exact=True).first.wait_for()
    page.goto(ORIGIN+"/admin")
    page.wait_for_url(ORIGIN+"/user")
    page.get_by_role("heading",name="Welcome back, Demo.").wait_for()
    page.screenshot(path=str(SCREENSHOTS / "smartlib-student.png"))
    page.get_by_role("link",name="AI Study Studio").click()
    page.get_by_role("button",name="Scan a page").click()
    page.get_by_role("heading",name="Capture one page").wait_for(timeout=5000)
    buf=BytesIO()
    Image.new("RGB",(300,450),"white").save(buf,format="PNG")
    page.get_by_label("Upload photo", exact=True).set_input_files({"name":"page.png","mimeType":"image/png","buffer":buf.getvalue()})
    page.get_by_alt_text("Selected textbook page").wait_for()
    page.get_by_label("I confirm the image contains only one page.").check()
    page.get_by_role("button",name="Analyze single page").click()
    page.get_by_text(ANALYSIS["summary"],exact=True).wait_for()
    page.get_by_role("button",name="Q&A",exact=True).click()
    page.get_by_text("1. What is the topic?").wait_for()
    page.screenshot(path=str(SCREENSHOTS / "smartlib-scanner.png"))
    page.get_by_role("button",name="Ask this page").click()
    page.get_by_placeholder("Ask a question…").fill("What is this page about?")
    page.get_by_role("button",name="Send question").click()
    page.get_by_text("A grounded mock answer.").wait_for()
    assert state["questions"][-1]["document_id"] == "scan-one"
    assert state["questions"][-1]["page"] == 1
    page.get_by_role("button",name="Practice & revision",exact=True).click()
    page.get_by_label("Study source").select_option("scan-one")
    page.get_by_label("Page scope").select_option("1")
    page.get_by_role("button",name="Generate mcq quiz",exact=True).click()
    page.get_by_text("What is the topic?",exact=False).first.wait_for()
    assert state["study_requests"][-1]["document_id"]=="scan-one"
    assert state["study_requests"][-1]["page"]==1
    page.get_by_role("radio").first.check()
    page.get_by_role("button",name="Check answers").click()
    page.get_by_text("1 / 1 correct",exact=True).wait_for()
    page.get_by_role("button",name="Retake quiz").click()
    page.get_by_text("0 / 1 answered",exact=True).wait_for()
    page.get_by_role("button",name="Flashcards",exact=True).click()
    page.get_by_role("button",name="Generate flashcards",exact=True).click()
    page.get_by_role("button",name="Reveal answer").wait_for()
    assert page.get_by_text("Answer from the page.",exact=True).count()==0
    page.get_by_role("button",name="Reveal answer").click()
    page.get_by_text("Answer from the page.",exact=True).wait_for()
    page.get_by_role("button",name="Revision notes",exact=True).click()
    page.get_by_role("button",name="Generate revision notes",exact=True).click()
    page.get_by_text("Revision summary from the page.",exact=True).wait_for()
    page.get_by_role("button",name="Find books",exact=True).click()
    page.get_by_label("Subject or interest").fill("Python")
    page.get_by_role("button",name="Recommend books",exact=True).click()
    page.get_by_text("Matches your chosen topic.",exact=True).wait_for()
    assert state["recommendation_requests"][-1]["topic"]=="Python"
    page.get_by_role("link",name="Find in catalogue").click()
    page.get_by_label("Search title, author or ISBN").wait_for()
    assert page.get_by_label("Search title, author or ISBN").input_value()==BOOK["title"]
    page.set_viewport_size({"width":int(os.getenv("MOBILE_WIDTH","390")),"height":844})
    page.goto(ORIGIN+"/user")
    page.get_by_role("heading",name="Welcome back, Demo.").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2")
    page.screenshot(path=str(SCREENSHOTS / "smartlib-mobile.png"))
    page.get_by_role("button",name="Menu",exact=True).click()
    page.get_by_role("link",name="AI Study Studio").click()
    page.get_by_role("button",name="Scan a page").click()
    camera_input = page.get_by_label("Take photo with phone camera")
    assert camera_input.get_attribute("capture") == "environment"
    camera_input.set_input_files({"name":"phone-photo.png","mimeType":"image/png","buffer":buf.getvalue()})
    page.get_by_alt_text("Selected textbook page").wait_for()
    page.get_by_label("I confirm the image contains only one page.").check()
    page.get_by_role("button",name="Analyze single page").click()
    page.get_by_text(ANALYSIS["summary"],exact=True).wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Mobile scanner overflow"
    if ORIGIN.startswith("http:"):
        assert not page.get_by_role("button",name="Live camera").count()
    page.get_by_role("button",name="Practice this page",exact=True).click()
    page.get_by_label("Study source").wait_for()
    assert page.get_by_label("Study source").input_value()=="scan-one"
    assert page.get_by_label("Page scope").input_value()=="1"
    page.get_by_role("button",name="Generate mcq quiz",exact=True).click()
    page.get_by_role("radio").first.wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Mobile practice overflow"
    page.get_by_role("button",name="Sign out").click()
    page.get_by_role("heading",name="Welcome to your library").wait_for()
    page.get_by_label("Username or email").fill("smartlib_admin")
    page.get_by_label("Password",exact=True).fill("example-password")
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.get_by_role("heading",name="Check your email").wait_for()
    assert page.evaluate("sessionStorage.getItem('smartlib-session-v2')") is None
    page.get_by_label("Verification code").fill("123456")
    page.get_by_role("button",name="Verify and sign in").click()
    page.get_by_role("heading",name="Welcome, SmartLib").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Mobile admin overflow"
    page.get_by_role("button",name="Menu",exact=True).click()
    page.get_by_role("link",name="Overview",exact=True).wait_for()
    page.get_by_role("link",name="Members",exact=True).click()
    page.get_by_text("demo_student",exact=True).wait_for()
    page.get_by_role("button",name="Remove member",exact=True).click()
    page.get_by_text("Remove Demo Student (@demo_student)?",exact=False).wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Mobile removal dialog overflow"
    page.get_by_role("button",name="Cancel",exact=True).click()
    assert not errors, errors
    browser.close()
    print("PASS: registration, verification, shared sign-in and OTP (mocked), role routing, member removal with confirmation and conflict handling, catalogue, page scanner/Q&A, page-scoped chat, study quiz/flashcards/revision and recommendations, mobile admin/student")
