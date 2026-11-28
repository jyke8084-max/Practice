# JobTracker: manual verification checklist

| ID | Test | Expected result |
|---|---|---|
| T01 | Register with valid fields | Account created and user can log in |
| T02 | Register with duplicate email | Validation error, duplicate account not created |
| T03 | Login with wrong password | Generic authentication error |
| T04 | Open employer-only page as applicant | HTTP 403 |
| T05 | Employer creates vacancy | Vacancy appears in open listings |
| T06 | Applicant applies to open vacancy | Application is created |
| T07 | Applicant applies twice | Duplicate application prevented |
| T08 | Employer handles own application | Status is updated |
| T09 | Employer handles another employer's application | HTTP 403 |
| T10 | Application participants open chat | Messages are saved and displayed |
| T11 | Non-participant opens application chat | HTTP 403 |
| T12 | Request public vacancy API | JSON list returned |
| T13 | Request `/api/me` without login | Redirect to login |
| T14 | Request health endpoint | JSON status `ok` |
| T15 | Password reset token | Valid token works once and expires |

Run these checks in a local environment with PostgreSQL and configured environment variables. This checklist is not a claim that all cases have been executed.
