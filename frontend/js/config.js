/* iCARE frontend — API base.
 *
 * The API is same-origin when this page is served by the FastAPI backend:
 * ICARE_API is empty, so every call below is a relative /api/... request
 * against the same host that served this page. If the frontend is ever
 * served from a different origin during development, set ICARE_API to the
 * backend origin here (for example "http://127.0.0.1:8000") — never commit
 * a production origin into this file.
 */
const ICARE_API = "";
