# MvStudios — local full-stack edition

A photography portfolio, booking-request form, and protected studio dashboard.
This downloadable edition adds a Python/SQLite backend to the original frontend demo.
It does not change the previously published private Site.

## Run on your computer

Requires Python 3.10 or newer. No pip packages, Node.js, or database service required.

1. Extract the ZIP and open a terminal inside `luma-source`.
2. Start the server:

   Windows: `py server.py`

   macOS / Linux: `python3 server.py`

3. Open http://localhost:8000 in your browser. Keep the terminal running.
4. Stop with Ctrl+C.

Do not open index.html directly: the booking API needs the server.
If port 8000 is busy, change PORT in `.env` and use the new port in your browser.

## Credentials

Your generated local administrator username and password are in `CREDENTIALS.txt`.
The backend reads the matching values from `.env` (environment variables take precedence).
Change ADMIN_PASSWORD in `.env` and restart the server to set your own password.
When hosting, set `ADMIN_PASSWORD` and `ADMIN_USERNAME` in the host's environment/secrets settings
(the username defaults to `admin` if it is not configured in `.env`). Set `HOST` to `0.0.0.0`
and use the host-provided `PORT` so the service is reachable through the host's network.
Do not commit `.env` or `CREDENTIALS.txt` to a public repository.
There are no external API keys, payment credentials, database passwords, or email credentials.
The generated login is for this edition only, not the hosted Site or ChatGPT.

## Use the website

- Browse the portfolio and filter by Portrait, Editorial, or Brand.
- Choose a session to open the booking form.
- Enter a name, email, future date, time, and optional brief, then submit.
- Requests persist in SQLite across browser refreshes and server restarts.
- Review requests, change their status, delete them, or export CSV.
- Click Studio dashboard to open the on-page username and password form.
- In the dashboard, upload a separate JPEG, PNG, or WebP image for Portrait, Editorial, or Brand. Add a caption and adjust the face-position crop for each upload. Each category keeps up to five images; its tab shows the current image and previous uploads.
- Click any site image to open a large preview over a dimmed background.
- Sign out when finished. Sign-in sessions expire after eight hours or a server restart.
- Booking slots are preferences, not live availability. Confirm details with clients separately.
- No confirmation email is sent and no payment is taken.

## Project structure

- `public/index.html`: complete frontend (HTML, CSS, JavaScript).
- `public/portfolio-history.js`: portfolio category gallery, image captions, crop focus, and lightbox.
- `public/studio-login.js`: on-page studio login form and authenticated dashboard handoff.
- `public/uploads/`: images uploaded for individual portfolio categories (created on first upload).
- `server.py`: HTTP routes, session authentication, validation, and SQLite persistence.
- `.env`: local admin credentials and port configuration.
- `.env.example`: configuration template for a fresh installation.
- `CREDENTIALS.txt`: your generated local login.
- `data/mvstudios.sqlite3`: automatically created when the server starts; stores bookings and image mappings. An existing `data/luma.sqlite3` is migrated automatically.
- `.gitignore`: excludes credentials, local data, and Python caches.

## Frontend and backend connection

The frontend uses same-origin fetch requests. POST /api/bookings accepts public booking
requests. POST /api/login creates an HttpOnly session cookie. GET /api/bookings lists
requests only after sign-in. PATCH and DELETE /api/bookings/{id} require sign-in.
POST /api/logout ends the session. GET /api/images returns the current portfolio images
and up to four previous images per category; POST /api/images/{category} adds an image
with a required caption and crop-focus value to that category's five-image history and
requires sign-in. Uploads are limited to JPEG, PNG, or WebP files up to 8 MB. Database
queries use SQL parameters.

## Customize and practise

Edit the CSS variables near the top of public/index.html to change colors.
Edit its text, image URLs, session cards, and footer to personalise the studio.
The `fields` and service/time validation in server.py must match frontend options.
Restart Python after backend edits; refresh the browser after frontend edits.
Portfolio images use bundled local assets and can be replaced in the dashboard.
Google Fonts load from Google Fonts and need internet; local image files do not.
Replace the illustrative stock portfolio and prices before presenting this as a real studio.
To back up bookings and uploaded images, stop the server and copy data/mvstudios.sqlite3 and
public/uploads/ (if created) to a safe location.

## Deployment limits

This is a single-admin development edition. It binds only to 127.0.0.1 by default; hosting
requires setting HOST to 0.0.0.0.
The Python standard-library HTTP server is not a production application server.
Do not expose it directly to the internet. Before commercial deployment, use an
appropriate production server and HTTPS, configure secure cookies and masked login UI,
add booking spam controls and operational backups, and integrate email/payment providers
with your own credentials if needed. Multi-business accounts and live calendar conflict
checking are not implemented. Local data does not sync to the original hosted demo.

## Verification

Backend checked: unauthorized access, booking creation, login, listing, status updates,
delete, and logout. Frontend JavaScript syntax checked. The original visual frontend was
browser-reviewed; the new local API integration has not had a full browser end-to-end test.
