"""
Basement Reno Salesforce Portal Sync
------------------------------------
Logs into the Salesforce Experience Cloud portal, saves Account Summary,
Chatter messages (named by date/time and author), and full-size Chatter photos
(also named by date/time and author) into downloads/YYYY-MM-DD/.
"""

import hashlib
import os
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()

LOGIN_URL = os.environ["SF_LOGIN_URL"]
USERNAME = os.environ["SF_USERNAME"]
PASSWORD = os.environ["SF_PASSWORD"]

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = BASE_DIR / "dist"
TODAY_DIR = DIST_DIR / "raw_downloads"
PHOTOS_DIR = TODAY_DIR / "photos"


def resolve_relative_date(ts_str: str) -> str:
    """Convert Salesforce relative timestamps ('Two days ago at 11:06 AM', 'Yesterday at ...') to YYYY-MM-DD_HH-MM."""
    s = ts_str.strip()
    now = datetime.now()
    word_nums = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    target_date = None
    low = s.lower()
    if low.startswith("today"):
        target_date = now.date()
    elif low.startswith("yesterday"):
        target_date = (now - timedelta(days=1)).date()
    else:
        m_days = re.match(r"^(\w+|\d+)\s+days?\s+ago", low)
        if m_days:
            raw_n = m_days.group(1)
            days = int(raw_n) if raw_n.isdigit() else word_nums.get(raw_n)
            if days is not None:
                target_date = (now - timedelta(days=days)).date()

    if target_date is not None:
        m_time = re.search(r"(\d{1,2}:\d{2}\s*(?:AM|PM))", s, re.I)
        if m_time:
            try:
                t = datetime.strptime(m_time.group(1).upper(), "%I:%M %p").time()
                return f"{target_date.isoformat()}_{t.strftime('%H-%M')}"
            except ValueError:
                pass
        return target_date.isoformat()

    m_abs = re.match(r"^([A-Za-z]+\s+\d{1,2},\s+\d{4})\s+at\s+(\d{1,2}:\d{2}\s*(?:AM|PM))", s, re.I)
    if m_abs:
        try:
            dt = datetime.strptime(f"{m_abs.group(1)} {m_abs.group(2).upper()}", "%B %d, %Y %I:%M %p")
            return dt.strftime("%Y-%m-%d_%H-%M")
        except ValueError:
            pass
    return s


def safe_filename(
    url: str,
    content_type: str,
    content_disposition: str,
    idx: int,
    author: str = "Unknown",
    ts: str = "unknown_date",
) -> str:
    ext = ".jpg"
    if "png" in content_type:
        ext = ".png"
    elif "webp" in content_type:
        ext = ".webp"
    elif "gif" in content_type:
        ext = ".gif"

    orig_stem = f"photo_{idx:03d}"
    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";\r\n]+)"?', content_disposition or "", re.I)
    if m:
        orig_name = Path(m.group(1).strip()).name
        if "." in orig_name:
            orig_stem = Path(orig_name).stem
            ext = Path(orig_name).suffix.lower() or ext
        else:
            orig_stem = orig_name

    clean_author = re.sub(r'[<>:"/\\|?*\r\n]+', "_", author)[:35].strip("_") or "Unknown"
    clean_ts = re.sub(r'[<>:"/\\|?*\r\n]+', "_", ts)[:35].strip("_") or "unknown_date"
    clean_stem = re.sub(r'[<>:"/\\|?*\r\n]+', "_", orig_stem)[:50].strip("_")
    return f"{clean_ts}_{clean_author}_{clean_stem}{ext}"


def main() -> None:
    import hashlib, json, logging, shutil, sys
    started_at = datetime.now()
    no_debug = "--no-debug" in sys.argv
    logging.basicConfig(
        level=logging.INFO if no_debug else logging.DEBUG,
        format="%(asctime)s [%(levelname)s] [sync_portal] %(message)s",
        handlers=[logging.NullHandler()] if no_debug else [logging.FileHandler(DIST_DIR / "debug.log", encoding="utf-8")],
    )
    logging.debug("============================================================")
    logging.debug("START sync_portal (reset=%s)", "--reset" in sys.argv)
    logging.debug("============================================================")
    seen_file = TODAY_DIR.parent / "seen_posts.json"
    if "--reset" in sys.argv:
        if TODAY_DIR.exists():
            shutil.rmtree(TODAY_DIR)
        if seen_file.exists():
            seen_file.unlink()
        tl_dir = DIST_DIR / "timeline"
        if (tl_dir / "data.js").exists():
            (tl_dir / "data.js").unlink()
        if tl_dir.exists():
            for d in tl_dir.iterdir():
                if d.is_dir() and len(d.name) == 10 and d.name[4] == "-" and d.name[7] == "-":
                    shutil.rmtree(d)
        print("Reset raw_downloads, seen_posts.json, and timeline data.")
    seen_posts = set(json.loads(seen_file.read_text(encoding="utf-8"))) if seen_file.exists() else set()
    TODAY_DIR.mkdir(parents=True, exist_ok=True)
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        def _progress(detail, done=0, total=0, rate=None):
            payload = {"stage": "sync", "done": done, "total": total, "detail": detail}
            if rate:
                payload["rate"] = rate
            (DIST_DIR / "progress.json").write_text(json.dumps(payload), encoding="utf-8")

        context = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        page = context.new_page()

        print("Opening Salesforce login page...")
        _progress("Logging into Salesforce...")
        page.goto(LOGIN_URL, wait_until="networkidle", timeout=60000)

        user_input = page.locator("input[type='email'], input[name='username'], input#username").first
        pass_input = page.locator("input[type='password'], input[name='pw'], input#password").first
        user_input.fill(USERNAME)
        pass_input.fill(PASSWORD)

        submit_btn = page.locator("input[type='submit'], button[type='submit'], button:has-text('Log in')").first
        submit_btn.click()

        page.wait_for_load_state("networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        print(f"Landed on: {page.url}")
        _progress("Scraping account summary...")

        # 1. Extract Account Summary, Payments, and Change Orders directly from DOM into account_summary.json
        acct = page.evaluate("""() => {
            const summary_rows = [], payment_rows = [], change_order_rows = [];
            document.querySelectorAll('table tr').forEach(tr => {
                const cells = Array.from(tr.querySelectorAll('th, td')).map(c => c.innerText.trim());
                if (cells.length === 2 && /\\$[\\d,]+\\.\\d{2}\\s*CAD$/.test(cells[1])) {
                    summary_rows.push({ label: cells[0], value: cells[1] });
                } else if (cells.length >= 6 && cells[0].startsWith('OGC-')) {
                    if (cells[0].startsWith('OGC-CO-')) {
                        const off = (cells.length >= 7 || cells[3] === cells[2]) ? 1 : 0;
                        change_order_rows.push({
                            tx: cells[0], date: cells[1], summary: cells[2],
                            subtotal: cells[3 + off] || '', total: cells[4 + off] || '', status: cells[5 + off] || 'Approved'
                        });
                    } else {
                        payment_rows.push({ tx: cells[0], date: cells[1], summary: cells[2], subtotal: cells[3], total: cells[4], status: cells[5] });
                    }
                }
            });
            return { summary_rows, payment_rows, change_order_rows };
        }""")
        (TODAY_DIR / "account_summary.json").write_text(json.dumps(acct, indent=2), encoding="utf-8")
        print(f"Saved account_summary.json ({len(acct['summary_rows'])} summary, {len(acct['payment_rows'])} payments, {len(acct['change_order_rows'])} change orders)")
        _progress("Scraping Chatter messages...")

        # 2. Navigate to My Group tab (falls back to Chatter)
        feed_tab = page.locator("a:has-text('My Group'), span:has-text('My Group')").first
        if feed_tab.count() == 0:
            feed_tab = page.locator("a:has-text('Chatter'), span:has-text('Chatter')").first
        feed_tab.click()
        page.wait_for_load_state("networkidle", timeout=60000)
        page.wait_for_timeout(3000)

        # Keep scrolling and clicking "Show more" until the full Chatter history loads
        misses = 0
        for _ in range(100):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(1200)
            show_more = page.locator("a:has-text('Show more'), button:has-text('Show more'), span:has-text('Show more'), [title*='Show more' i]").last
            if show_more.count() > 0 and show_more.is_visible():
                try:
                    show_more.scroll_into_view_if_needed()
                    show_more.click()
                    page.wait_for_timeout(2500)
                    misses = 0
                except Exception:
                    misses += 1
            else:
                misses += 1
            if misses >= 2:
                break

        # 3. Extract individual Chatter messages into downloads/YYYY-MM-DD/messages/
        messages_dir = TODAY_DIR / "messages"
        messages_dir.mkdir(parents=True, exist_ok=True)
        posts = page.evaluate(
            """() => {
                const items = document.querySelectorAll('.feeditem, .cuf-feedItem, .forceChatterFeedItem, [data-feed-item-id]');
                const out = [];
                items.forEach(el => {
                    const authorEl = el.querySelector('.feeditemauthor, .cuf-actorLink, .uiOutputText, a[data-aura-rendered-by]');
                    const timeEl = el.querySelector('.feeditemtimestamp, .cuf-timestamp, time, a[title*=":"]');
                    const bodyEl = el.querySelector('.feeditemtext, .cuf-body, .feeditemcommentbody');
                    const text = (bodyEl?.innerText || el.innerText || '').trim();
                    let author = (authorEl?.innerText || '').trim().split('\\n')[0];
                    if (!author) author = (el.innerText || '').trim().split('\\n')[0];
                    const headerMatch = (el.innerText || '').match(/—\\s*([^(\\n]+)/);
                    if (headerMatch) author = headerMatch[1].trim();
                    author = author.replace(/\\s*\\(.*?\\)/g, '').trim() || 'Unknown';
                    if (author.length > 50) author = 'Unknown';
                    const ts = (timeEl?.innerText || 'unknown_date').trim();
                    const postId = el.getAttribute('data-feed-item-id') || el.getAttribute('data-id') || el.id || '';
                    if (text) out.push({ id: postId, author, ts, text });
                });
                return out;
            }"""
        )
        saved_msgs = 0
        for idx, post in enumerate(posts, start=1):
            lower_text = post["text"].lower()
            if "posted a file" in lower_text:
                logging.debug("[TEXT %d/%d] Skipping photo-wrapper post (%s)", idx, len(posts), post["author"])
                continue
            pid = post["id"] or hashlib.sha1(f"{post['author']}|{post['ts']}|{post['text'][:80]}".encode("utf-8")).hexdigest()[:16]
            if pid in seen_posts:
                logging.debug("[TEXT %d/%d] Already seen pid=%s (%s, %s)", idx, len(posts), pid, post["author"], post["ts"])
                continue
            clean_author = re.sub(r'[<>:"/\\|?*\r\n]+', "_", post["author"])[:40].strip("_") or "Unknown"
            resolved_ts = resolve_relative_date(post["ts"])
            clean_ts = re.sub(r'[<>:"/\\|?*\r\n]+', "_", resolved_ts)[:40].strip("_") or "unknown_date"
            fname = f"{clean_ts}_{clean_author}_{idx:03d}.txt"
            (messages_dir / fname).write_text(
                f"Author: {post['author']}\nDate: {resolved_ts}\n\n{post['text']}\n",
                encoding="utf-8",
            )
            seen_posts.add(pid)
            saved_msgs += 1
            logging.debug("[TEXT %d/%d] Saved %s (pid=%s, author=%s, ts=%s, chars=%d)", idx, len(posts), fname, pid, post["author"], resolved_ts, len(post["text"]))
            _progress("Scraping Chatter messages", idx, len(posts))
        seen_file.write_text(json.dumps(sorted(seen_posts), indent=2), encoding="utf-8")
        print(f"Saved {saved_msgs} new Chatter messages to {messages_dir} ({len(seen_posts)} total seen)")
        _progress("Scanning photo posts...")

        # 4. Collect photo posts ("posted a file" / IMG_ / Download jpeg|png) and fetch details page for Last Modified & Owner
        photo_posts = page.evaluate(
            """() => {
                const seen = new Set();
                const out = [];
                const toFullSize = (raw) => {
                    try {
                        const u = new URL(raw, window.location.href);
                        if (u.pathname.includes('renditionDownload')) {
                            const vid = u.searchParams.get('versionId');
                            if (vid) return `${u.origin}/sfc/servlet.shepherd/version/download/${vid}`;
                        }
                        if (u.searchParams.has('rendition')) {
                            u.searchParams.delete('rendition');
                            return u.toString();
                        }
                        return u.toString();
                    } catch {
                        return raw;
                    }
                };
                document.querySelectorAll('.feeditem, .cuf-feedItem, .forceChatterFeedItem, [data-feed-item-id]').forEach(post => {
                    const text = post.innerText || '';
                    if (!text.includes('posted a file') && !text.includes('IMG_')) return;
                    const dlLink = post.querySelector('a[href*="shepherd"], a[href*="FileDownload"], img[src*="shepherd"]');
                    if (!dlLink) return;
                    const rawUrl = dlLink.href || dlLink.src;
                    const fullUrl = toFullSize(rawUrl);
                    if (seen.has(fullUrl)) return;
                    seen.add(fullUrl);
                    const detailLink = post.querySelector('a[href*="/069"], a[href*="contentDocumentId"]');
                    out.push({
                        url: fullUrl,
                        detailUrl: detailLink ? detailLink.href : null,
                    });
                });
                return out;
            }"""
        )

        print(f"Found {len(photo_posts)} photo posts.")
        _progress(f"Preparing {len(photo_posts)} photo posts...")
        detail_page = context.new_page()
        downloaded = 0
        detail_page.close()

        # Batch-download pending photo bytes in parallel using Playwright's authenticated cookies
        import requests as _req
        from concurrent.futures import ThreadPoolExecutor, as_completed
        sess = _req.Session()
        for ck in context.cookies():
            sess.cookies.set(ck["name"], ck["value"], domain=ck.get("domain", ""))
        pending_items = []
        for idx, item in enumerate(photo_posts, start=1):
            abs_url = urljoin(page.url, item["url"])
            photo_id = f"photo:{hashlib.sha1(abs_url.encode('utf-8')).hexdigest()[:16]}"
            if photo_id in seen_posts:
                logging.debug("[PHOTO %d/%d] Already seen %s (%s)", idx, len(photo_posts), photo_id, abs_url)
                continue
            pending_items.append((idx, item, abs_url, photo_id))

        def _fetch_photo(entry):
            idx, item, abs_url, photo_id = entry
            author, ts = "Unknown", "unknown_date"
            if item.get("detailUrl"):
                try:
                    dr = sess.get(item["detailUrl"], timeout=15)
                    if dr.ok:
                        dtext = re.sub(r"<[^>]+>", " ", dr.text)
                        m_owner = re.search(r'(?:Owned by|Owner|Uploaded By|Created By)\s*[:\s]+([^\n<]+)', dtext, re.I)
                        if m_owner:
                            author = re.sub(r'\s*\(.*?\)', '', m_owner.group(1)).strip()[:35] or "Unknown"
                        m_mod = re.search(r'Last Modified\s*[:\s]+([A-Za-z0-9, :/]+)', dtext, re.I)
                        if m_mod:
                            ts = resolve_relative_date(m_mod.group(1).strip())
                except Exception:
                    pass
            r = sess.get(abs_url, timeout=30)
            r.raise_for_status()
            return idx, item, abs_url, photo_id, author, ts, r.headers, r.content

        print(f"Batch-downloading {len(pending_items)} photos (8 workers)...")
        _progress("Downloading photos...", 0, len(pending_items))
        dl_bytes = 0
        dl_t0 = time.monotonic()
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(_fetch_photo, e) for e in pending_items]
            for done_cnt, fut in enumerate(as_completed(futs), start=1):
                try:
                    idx, item, abs_url, photo_id, author, ts, hdrs, data = fut.result()
                    dl_bytes += len(data)
                    mbps = (dl_bytes * 8) / (max(0.1, time.monotonic() - dl_t0) * 1_000_000)
                    rate_str = f"{mbps:.1f} Mbps" if mbps >= 1 else f"{mbps * 1000:.0f} Kbps"
                    _progress("Downloading photos...", done_cnt, len(pending_items), rate=rate_str)
                    ctype = hdrs.get("content-type", "").lower()
                    if "image" not in ctype or len(data) < 5000:
                        continue
                    cdisp = hdrs.get("content-disposition", "")
                    orig_stem, ext = f"photo_{idx:03d}", ".jpg"
                    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";\r\n]+)"?', cdisp, re.I)
                    if m:
                        orig_name = Path(m.group(1).strip()).name
                        if "." in orig_name:
                            orig_stem = Path(orig_name).stem
                            ext = Path(orig_name).suffix.lower() or ext
                    clean_stem = re.sub(r'[<>:"/\\|?*\r\n]+', "_", orig_stem)[:50].strip("_")
                    clean_author = re.sub(r'[<>:"/\\|?*\r\n]+', "_", author)[:35].strip("_") or "Unknown"
                    fname = f"{clean_stem}_{clean_author}{ext}"
                    out_path = PHOTOS_DIR / fname
                    if not out_path.exists():
                        out_path.write_bytes(data)
                        try:
                            dt = datetime.strptime(ts, "%Y-%m-%d_%H-%M")
                            epoch = dt.timestamp()
                            os.utime(out_path, (epoch, epoch))
                        except Exception:
                            pass
                        downloaded += 1
                        logging.debug("[PHOTO %d/%d] Saved %s (%d bytes, author=%s, ts=%s, id=%s)", idx, len(photo_posts), fname, len(data), author, ts, photo_id)
                    seen_posts.add(photo_id)
                except Exception as exc:
                    logging.debug("[PHOTO] Batch download failed: %s", exc)
        seen_file.write_text(json.dumps(sorted(seen_posts), indent=2), encoding="utf-8")
        print(f"Downloaded {downloaded} new photos to {PHOTOS_DIR}")
        browser.close()

    elapsed = (datetime.now() - started_at).total_seconds()
    all_photos = list(PHOTOS_DIR.glob("*"))
    total_mb = sum(f.stat().st_size for f in all_photos if f.is_file()) / (1024 * 1024)
    total_msgs = len(list(messages_dir.glob("*.txt")))
    sync_stats = {
        "last_fetched": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_photos": len(all_photos),
        "total_mb": round(total_mb, 1),
        "total_messages": total_msgs,
        "elapsed_seconds": round(elapsed, 1),
    }
    logging.debug("============================================================")
    logging.debug("END sync_portal: %s", json.dumps(sync_stats))
    logging.debug("============================================================")
    print(f"Sync complete ({len(all_photos)} photos, {total_mb:.1f} MB, {total_msgs} messages, {elapsed:.1f}s)")


if __name__ == "__main__":
    main()
