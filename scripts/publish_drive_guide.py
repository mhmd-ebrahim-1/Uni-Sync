import os
import sys
import json
import subprocess
from pathlib import Path
from googleapiclient.http import MediaFileUpload

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
import uni_sync

HTML_GUIDE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>UniSync — How This Google Drive Works Automatically</title>
<style>
  @page { size: A4; margin: 18mm 18mm 18mm 18mm; }
  body {
    font-family: "Segoe UI", Tahoma, Arial, sans-serif;
    color: #1e293b;
    line-height: 1.65;
    margin: 0;
    padding: 0;
  }
  .hero {
    background-color: #0f172a;
    color: #ffffff;
    padding: 24px 28px;
    border-radius: 10px;
    margin-bottom: 22px;
  }
  .hero h1 {
    margin: 0 0 8px 0;
    font-size: 24px;
    letter-spacing: 0.3px;
  }
  .hero p {
    margin: 0;
    font-size: 14px;
    color: #cbd5e1;
  }
  .repo-box {
    background-color: #eff6ff;
    border: 2px solid #2563eb;
    border-radius: 8px;
    padding: 14px 18px;
    margin-bottom: 22px;
  }
  .repo-box strong {
    color: #1d4ed8;
    font-size: 15px;
  }
  .repo-box a {
    color: #1d4ed8;
    font-weight: bold;
    text-decoration: underline;
    font-size: 15px;
  }
  h2 {
    color: #0f172a;
    font-size: 17px;
    border-bottom: 2px solid #e2e8f0;
    padding-bottom: 6px;
    margin-top: 22px;
    margin-bottom: 10px;
  }
  ul, ol {
    margin-top: 6px;
    margin-bottom: 12px;
    padding-left: 22px;
  }
  li {
    margin-bottom: 6px;
    font-size: 13.5px;
  }
  p {
    font-size: 13.5px;
    margin: 8px 0;
  }
  .rtl-section {
    direction: rtl;
    text-align: right;
    background-color: #f8fafc;
    border-right: 4px solid #2563eb;
    padding: 16px 20px;
    border-radius: 6px;
    margin-top: 22px;
  }
  .rtl-section h2 {
    border-bottom: 1px solid #cbd5e1;
    margin-top: 0;
  }
  .footer {
    margin-top: 26px;
    padding-top: 12px;
    border-top: 1px solid #e2e8f0;
    font-size: 12px;
    color: #64748b;
    text-align: center;
  }
  code {
    background-color: #f1f5f9;
    padding: 2px 6px;
    border-radius: 4px;
    font-family: Consolas, monospace;
    font-size: 12.5px;
  }
</style>
</head>
<body>

  <div class="hero">
    <h1>UniSync — Automated Academic Drive Engine</h1>
    <p>How this Google Drive stays synchronized 24/7 with the University Faculty Portal — and how any cohort can deploy their own instance.</p>
  </div>

  <div class="repo-box">
    <strong>Official Open-Source GitHub Repository:</strong><br>
    <a href="https://github.com/mhmd-ebrahim-1/Uni-Sync">https://github.com/mhmd-ebrahim-1/Uni-Sync</a><br>
    <span style="font-size: 12.5px; color: #334155;">Visit the repository for full source code, step-by-step setup documentation, Fork instructions, and contributions.</span>
  </div>

  <h2>1. How Does This Drive Update Automatically?</h2>
  <p>This Google Drive is powered by <strong>UniSync</strong>, an automated Python synchronization engine that runs continuously in the background:</p>
  <ol>
    <li><strong>Portal Monitoring:</strong> Logs into the University Faculty Portal automatically every 2 hours and scans all registered courses for new or updated materials (direct downloads, online e-book PDFs, and external cloud links).</li>
    <li><strong>Smart Classification &amp; PDF Conversion:</strong> Categorizes materials into <code>Lectures</code>, <code>Summaries</code>, and <code>Questions</code>, and converts PowerPoint/Word/Image files into clean, ready-to-read PDFs via LibreOffice &amp; Pillow.</li>
    <li><strong>Manual Summaries &amp; Question Banks:</strong> Monitors local study folders so student-made summaries and question banks are automatically uploaded to the matching Drive folder.</li>
    <li><strong>Zero-Duplicate Guarantee:</strong> Uses SHA-256 content hashing and Read-After-Write Google Drive API v3 verification so files are never duplicated, and updated lectures replace older versions cleanly in place.</li>
    <li><strong>Instant Alerts:</strong> Dispatches notifications via Windows Desktop Toast, Telegram Bot, or Email whenever new materials arrive.</li>
  </ol>

  <h2>2. Want to Build the Same System for Your Cohort?</h2>
  <p>UniSync is completely <strong>configuration-driven</strong> and built for any academic level, semester, or cohort — no source-code edits required:</p>
  <ul>
    <li>Clone or <strong>Fork</strong> the repository from <a href="https://github.com/mhmd-ebrahim-1/Uni-Sync">github.com/mhmd-ebrahim-1/Uni-Sync</a>.</li>
    <li>Follow the <code>README.md</code> guide to create your Google Drive OAuth <code>credentials.json</code> and local <code>.env</code> file.</li>
    <li>Customize <code>config.json</code> with your cohort's Google Drive folder name, level, semester, and courses.</li>
    <li>Run <code>python uni_sync.py --setup</code> and schedule 24/7 background runs with one click!</li>
  </ul>

  <div class="rtl-section">
    <h2>نبذة سريعة للطلاب والدفعات القادمة (Arabic Quick Overview)</h2>
    <p>يتم تحديث وتنظيم هذا الدرايف تلقائياً على مدار الساعة بدون تدخل يدوي بواسطة مشروع <strong>UniSync</strong> المفتوح المصدر:</p>
    <ul>
      <li>يقوم النظام بفحص منصة الكلية تلقائياً كل ساعتين، وسحب أي محاضرات أو كتب إلكترونية أو بنوك أسئلة جديدة فور نزولها.</li>
      <li>يحوّل ملفات الباوربوينت والوورد تلقائياً إلى <strong>PDF</strong>، ويصنّفها بدقة داخل مجلدات (<code>Lectures</code> / <code>Summaries</code> / <code>Questions</code>) بدون أي تكرار.</li>
      <li><strong>لدفعات الكلية الأصغر أو أي طالب يريد تطبيق نفس الفكرة لدفعته:</strong> الكود بالكامل مجاني ومفتوح المصدر ومشروح خطوة بخطوة على GitHub — يمكنك عمل <strong>Fork</strong> وتشغيله لدفعتك في دقائق عبر الرابط:<br>
      <a href="https://github.com/mhmd-ebrahim-1/Uni-Sync">https://github.com/mhmd-ebrahim-1/Uni-Sync</a></li>
    </ul>
  </div>

  <div class="footer">
    Powered by <strong>UniSync</strong> &bull; Faculty of Artificial Intelligence, Kafr El Sheikh University &bull; <a href="https://github.com/mhmd-ebrahim-1/Uni-Sync">github.com/mhmd-ebrahim-1/Uni-Sync</a>
  </div>

</body>
</html>
"""


def publish_drive_guide():
    dm = uni_sync.DriveManager()
    dm.authenticate()

    root_id = dm.find_main_root()
    print(f"[INFO] Target Google Drive Root: {uni_sync.DRIVE_ROOT_NAME} (ID: {root_id})")

    # 1. Generate clean PDF using LibreOffice (or Google Doc conversion fallback)
    temp_dir = PROJECT_ROOT / "logs"
    temp_dir.mkdir(exist_ok=True)
    html_path = temp_dir / "UniSync_Guide.html"
    pdf_path = temp_dir / "UniSync_Guide.pdf"
    html_path.write_text(HTML_GUIDE, encoding="utf-8")

    # Upload HTML as Google Doc first, then export as crisp PDF (native Google rendering handles Arabic + English + clickable links 100% perfectly!)
    gdoc_title = "About UniSync — How This Drive Works (GitHub Repo)"
    pdf_filename = "UniSync — How This Drive Works (GitHub Repo).pdf"

    # Remove previous guide copies in root if re-run (idempotent)
    for target_name in [gdoc_title, pdf_filename]:
        exists, existing_id = dm.file_exists_on_drive(target_name, root_id)
        if exists and existing_id:
            print(f"[INFO] Updating existing guide file: {target_name} ({existing_id})")
            dm.service.files().delete(fileId=existing_id, supportsAllDrives=True).execute()

    # Upload HTML converted directly into a native Google Doc (searchable, zero download required, clickable links, renders on mobile & desktop!)
    media_html = MediaFileUpload(str(html_path), mimetype="text/html", resumable=False)
    gdoc_meta = {
        "name": gdoc_title,
        "parents": [root_id],
        "mimeType": "application/vnd.google-apps.document",
        "description": "Automated synchronization guide & official GitHub repository link: https://github.com/mhmd-ebrahim-1/Uni-Sync",
    }
    created_doc = dm.service.files().create(
        body=gdoc_meta,
        media_body=media_html,
        supportsAllDrives=True,
        fields="id, name, webViewLink, parents"
    ).execute()

    doc_id = created_doc["id"]
    print(f"[SUCCESS] Created Google Doc in Drive Root: '{created_doc['name']}'")
    print(f"          ID: {doc_id}")
    print(f"          Link: {created_doc.get('webViewLink')}")

    # Export that Google Doc to PDF and also upload or verify? Wait: having ONE clean file in the root (either PDF or Google Doc, or a dedicated folder) keeps the root uncluttered!
    # Let's export it to PDF and replace the Google Doc with a clean PDF (or keep PDF!) — wait: PDF previews natively in Google Drive with clickable links AND looks like a sleek 1-page document! Let's check exported PDF size!
    pdf_bytes = dm.service.files().export(fileId=doc_id, mimeType="application/pdf").execute()
    pdf_path.write_bytes(pdf_bytes)

    # Delete temporary Google Doc so there is only ONE ultra-clean PDF file in the root folder!
    dm.service.files().delete(fileId=doc_id, supportsAllDrives=True).execute()

    media_pdf = MediaFileUpload(str(pdf_path), mimetype="application/pdf", resumable=False)
    pdf_meta = {
        "name": pdf_filename,
        "parents": [root_id],
        "description": "How this Google Drive updates automatically via UniSync — GitHub Repo: https://github.com/mhmd-ebrahim-1/Uni-Sync",
    }
    created_pdf = dm.service.files().create(
        body=pdf_meta,
        media_body=media_pdf,
        supportsAllDrives=True,
        fields="id, name, size, webViewLink, parents"
    ).execute()

    # Read-After-Write verification
    verified = dm.service.files().get(
        fileId=created_pdf["id"],
        supportsAllDrives=True,
        fields="id, name, size, parents, webViewLink"
    ).execute()
    assert root_id in verified.get("parents", []), "RAW verification failed: wrong parent folder!"

    print(f"[VERIFIED] Uploaded clean PDF guide to Drive root:")
    print(f"           Name: {verified['name']}")
    print(f"           ID:   {verified['id']}")
    print(f"           Size: {int(verified.get('size', 0)) // 1024} KB")
    print(f"           URL:  {verified.get('webViewLink')}")

    # Cleanup temp HTML/PDF
    try:
        html_path.unlink(missing_ok=True)
        pdf_path.unlink(missing_ok=True)
    except Exception:
        pass


if __name__ == "__main__":
    publish_drive_guide()
