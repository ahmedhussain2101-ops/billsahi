# Deploying BillSahi to Vercel

BillSahi is a **Python FastAPI backend + a static front end**. That deploys to Vercel perfectly
well, but three things about this project will break if you just drag-and-drop it. They are already
fixed in this repository — this file explains what was changed and how to deploy.

---

## What was made Vercel-ready

| Problem | Fix in this repo |
|---|---|
| Vercel's Python runtime looks for an ASGI app named `app` | `api/index.py` exposes it, wrapping the same FastAPI app |
| A rewrite can hand the function the *destination* path instead of the real one | `api/index.py` restores the original path, so `/api/health` works either way |
| Serverless functions have a ~250 MB limit; `rapidocr-onnxruntime` alone is ~120 MB | `requirements.txt` is now the lean runtime set; OCR moved to `requirements-local.txt` |
| Vercel serves static files from `public/` | `scripts/sync_public.py` copies `frontend/` → `public/` |
| Vercel's bundler traces imports, not data files, so the tariff JSON could go missing | the tariff config is also embedded as Python in `backend/app/tariff/_embedded.py`, with a test that keeps the two identical |
| **Vercel caps a request body at 4.5 MB** — a phone photo of a bill is often larger | the browser now downscales photos to 1600px before uploading, and says so |

`vercel.json` wires all of it together.

---

## Deploy — option A: through GitHub (recommended, 5 minutes)

**1. Push the code to GitHub**

```bash
cd billsahi
git init
git add .
git commit -m "BillSahi"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/billsahi.git
git push -u origin main
```

**2. Import it into Vercel**

1. Go to <https://vercel.com> and sign up (GitHub login is easiest; the **Hobby** plan is free).
2. **Add New… → Project** → *Import* your `billsahi` repository.
3. On the configuration screen set exactly these:

   | Setting | Value |
   |---|---|
   | Framework Preset | **Other** |
   | Root Directory | `./` (leave as is) |
   | Build Command | *leave empty* |
   | Output Directory | *leave empty* |
   | Install Command | `pip install -r requirements.txt` (already in `vercel.json`) |

4. **Environment Variables** (same screen, expandable):

   | Name | Value |
   |---|---|
   | `ANTHROPIC_API_KEY` | your key — *optional*, see below |
   | `BILLSAHI_CLAUDE_MODEL` | `claude-haiku-5-5` |

5. Press **Deploy**. In about a minute you get `https://billsahi-xxxx.vercel.app`.

**3. Check it properly** — do not stop at the home page loading:

* open `https://your-app.vercel.app/api/health` → should return JSON with `"status": "ok"`
* open the site, tap a sample bill, run the audit, open the Urdu complaint
* upload a real photo of a bill and confirm it is read

---

## Deploy — option B: from the terminal (no GitHub needed)

```bash
cd billsahi
npm install -g vercel        # needs Node 18+
vercel login
vercel                       # answer the prompts; accept the detected settings
vercel --prod                # promote to a real production URL
```

To add the API key from the terminal:

```bash
vercel env add ANTHROPIC_API_KEY production     # paste the key when asked
vercel --prod                                   # redeploy so it takes effect
```

---

## What changes on Vercel — read this part

**1. Photo reading needs the API key.**
Local OCR is deliberately excluded from the serverless bundle (it is far too large). So on Vercel:

* **With** `ANTHROPIC_API_KEY` set → Claude Haiku reads photos and PDFs. This is the intended
  production setup, and costs well under one rupee per bill.
* **Without** it → PDFs are still read from their text layer, and the six-field manual form works
  in full. Photographs fall back to manual entry, with a friendly message. Every rule still runs.

**2. Upload size.** Vercel rejects request bodies over 4.5 MB. The front end now shrinks photos to
1600px before sending, which keeps every real bill photo well under the limit. PDFs are sent
untouched, so a very large scanned PDF may still be rejected — the app says so plainly and offers
manual entry. Earlier bills for the history tool are sent one at a time for the same reason.

**3. Sample bills.** The generated PDFs in `backend/app/static/samples/` are bundled explicitly via
`includeFiles` in `vercel.json`. If `/api/samples/late-reading-slab-jump/pdf` ever returns 404, that
line is the thing to check.

**4. Cold starts.** The first request after a few idle seconds takes a second or two. Normal for
serverless; the interface shows "Reading your bill…" meanwhile.

**5. Nothing is stored.** BillSahi never writes to disk, which happens to suit serverless perfectly —
Vercel's filesystem is read-only apart from `/tmp`. This is a genuine advantage of the design.

**6. Plan terms.** Vercel's free Hobby plan is for non-commercial personal use. Fine for a hackathon;
check the terms if this ever becomes a business.

---

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| **`[unused_function] The pattern "api/index.py" defined in functions doesn't match any Serverless Functions inside the api directory`** | **The `api/` folder did not reach GitHub.** Open your repo in the browser: there must be a folder `api/` containing `index.py`, at the top level next to `vercel.json`. If it is missing, add it: repo page → **Add file → Upload files** → drag the `api` folder in → Commit → then in Vercel press **Redeploy**. Also check Vercel → Settings → General → **Root Directory** is blank (the repo root, not a subfolder). The default `vercel.json` in this repo no longer contains a `functions` block, so this error cannot recur once you redeploy with the current code. |
| `404: NOT_FOUND` on every page | The project root is wrong. In Project → Settings → General, Root Directory must be the folder that contains `vercel.json` and `api/` |
| Home page loads, `/api/health` 404s | `api/index.py` is not in the deployed root. Check that `api/index.py` is committed |
| `FUNCTION_INVOCATION_FAILED` | Look at Vercel → your project → **Logs**. Most often a missing file in `includeFiles` |
| Sample PDFs 404 | Sample *downloads* need the `functions` block from `vercel.full.example.json`. The demo does not: the sample bills themselves are served as JSON from `/api/samples` and work without it. |
| Tariff or pricing error only on Vercel | Should no longer happen — the tariff config is embedded as Python in `backend/app/tariff/_embedded.py`, so it survives even if data files are not bundled. If you edit the tariff JSON, run `python scripts/make_embedded_tariff.py`. |
| Everything works but photos are not read | No `ANTHROPIC_API_KEY` set, and OCR is (intentionally) not installed on Vercel. Add the key, or use PDFs / manual entry |
| `413` or "too large" on upload | The file was still over 4.5 MB after downscaling — usually a big scanned PDF. Use a photo instead |
| Changed the front end but the site looks the same | Run `python scripts/sync_public.py`, commit, redeploy — Vercel serves `public/` |
| Duplicate-bill link, earlier-bills history, or reference checker missing | Upload the updated `frontend/` **and** `public/` files (Vercel serves `public/`), then redeploy |
| Build fails installing dependencies | Make sure `requirements.txt` is the lean one (no `rapidocr-onnxruntime`) |

---

## Keeping both worlds working

```bash
# local, full features (OCR + sample generation + tests)
pip install -r requirements-local.txt
python scripts/make_sample_bills.py
./run.sh                                   # http://localhost:8000

# before every deploy
python scripts/sync_public.py              # frontend/ -> public/
git add . && git commit -m "..." && git push    # Vercel redeploys automatically
```

`frontend/` is the source of truth for the interface. `public/` is the copy Vercel serves.
Edit `frontend/`, run the sync script, commit.
