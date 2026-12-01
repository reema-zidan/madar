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
- Contact page: `http://127.0.0.1:3000/contact.html`

The SQLite database is initialized automatically when the server starts.

## Notes

The project currently uses Python and SQLite as its tested local setup. Node.js and MySQL files are retained separately and are not required to run the current version.
