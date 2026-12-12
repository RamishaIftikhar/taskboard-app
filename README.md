# TaskBoard App

A small task manager (create / edit / complete / delete / search / filter tasks) built with
**Flask** and stored in **PostgreSQL**, deployed with **Docker Compose** by a **Jenkins** pipeline on AWS EC2.

- Selenium test suite: https://github.com/RamishaIftikhar/taskboard-selenium-tests
- Pipeline: [`Jenkinsfile`](Jenkinsfile): Checkout → Build → Deploy → Fetch Tests → Selenium tests in Docker → email results to the commit author

## Run locally

```bash
docker compose up -d --build     # app on http://localhost
docker compose down              # stop
```

## Endpoints

| Route | Purpose |
|-------|---------|
| `/` | task list, add form, search (`q`) and status filter (`status=all|open|done`) |
| `/tasks` (POST) | create task |
| `/tasks/<id>/edit` | edit task |
| `/tasks/<id>/toggle` (POST) | complete / reopen |
| `/tasks/<id>/delete` (POST) | delete |
| `/about` | about page |
| `/health` | JSON health check incl. DB connectivity |

_Pipeline email notification verified with Gmail SMTP._
