# Madar Tech Website

A responsive Arabic (RTL) website developed for **Madar Tech** in Khan Yunis, featuring the organization's identity, services, training programs, and contact information.

## Sections & Features

- Navigation Bar with links to the main website sections.
- Hero Section introducing Madar Tech.
- About Us section highlighting the mission and vision.
- Services including training, coworking spaces, training halls, and educational activities.
- Training Programs featuring Front-End Development, Artificial Intelligence, and Digital Skills.
- Why Madar section highlighting the organization's benefits.
- Contact page for visitor inquiries.
- Admin Dashboard for managing website content and settings.
- Admin users page for securely managing accounts, roles, statuses, and passwords.

## Tech Stack

- HTML5
- CSS3
- Bootstrap
- Vanilla JavaScript
- Python
- SQLite

## Project Structure

- `index.html` – Main website.
- `contact.html` – Contact page.
- `dashboard/` – Admin dashboard.
- `assets/` – Stylesheets, scripts, and images.
- `db/01_create_database.sql` – Database schema and initial data.
- `server.py` – Python web server and API.
- `db/madar-tech.db` – Local SQLite database (created automatically if missing).

## Requirements

- Python 3
- No additional Python packages are required if the project uses only the Python standard library.

## Run Locally

Open a terminal in the project directory and run:

```powershell
py server.py
```

Then open:

- Main website: `http://127.0.0.1:3000`
- Admin dashboard: `http://127.0.0.1:3000/dashboard/`
- Admin login: `http://127.0.0.1:3000/dashboard/login.html`
- Contact page: `http://127.0.0.1:3000/contact.html`

The SQLite database is initialized automatically when the server starts.
Four fictional sample user records are seeded automatically. They are not login credentials.

The dashboard redirects unauthenticated visitors to its standalone login page. On first run,
create the administrator account using the one-time setup form. Setup is limited to same-origin
local access. Use a unique password with at least 12 characters. Active administrators, editors,
and members use the same login page; an administrator assigns passwords when creating or editing
accounts. Passwords are stored as salted PBKDF2 hashes.

Administrators have full dashboard and user-management access. Editors can update site content,
sections, and media, but cannot manage accounts, view inquiries, or change theme settings. Members
can view permitted dashboard content and courses, update only their own name, email, or password,
and cannot edit site settings or other accounts. These permissions are checked by the API as well
as the dashboard UI. Sessions expire after eight hours and are cleared when the server restarts.

Dashboard failures use `dashboard/error.html`. To preview a scenario without sending a request or
changing data, open `/dashboard/error.html?preview=400` and choose another status from the list.
Available previews: 400, 401, 403, 404, 409, 413, 429, 500, and 503. Missing dashboard HTML pages
also return the branded 404 page.

For HTTPS deployments, set `COOKIE_SECURE=true` before starting the server. Keep the default
`HOST=127.0.0.1` for local development; do not expose the first-run setup server publicly.

## Notes

The project currently uses Python and SQLite as its tested local setup. Node.js and MySQL files are
retained separately and are not required to run the current version. The Node/MySQL server does not
implement dashboard authentication and returns `403` for dashboard writes, inquiries, and user data;
use `py server.py` for the authenticated dashboard.
