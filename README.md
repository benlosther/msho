# Meesho Bot v2 — Render Deploy

## One-Shot Deploy Steps

1. **GitHub pe push karo** — yeh poora folder ek repo mein daalo

2. **Render.com** → New → **Background Worker** (Web Service NAHI)

3. Connect GitHub repo

4. Settings:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python msh.py`

5. **Deploy** — bas itna hi

## Credentials (already baked in)
- Bot Token: set in render.yaml + hardcoded fallback
- Admin ID: 8693300983

## Notes
- DB `/tmp/meesho_data.db` — restart pe reset hoga (free tier limitation)
- Logs Render dashboard pe milenge
- Bot restart nahi karna padega — auto polling
