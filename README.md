# Student Result Portal

A web app I built to understand how role-based authentication works 
in practice. It simulates a college result management system where 
admins can manage students and results, while students can only 
view their own performance.

## Features
- Role-based login for Admin and Student
- Admin can add, edit, and delete students and their results
- Admin can view all students and results in one place
- Student can view semester-wise results with pass/fail status
- Failed subjects highlighted in red
- Overall performance summary card on student dashboard
- Flask session management for secure login/logout

## Tech Stack
- Frontend: HTML, CSS, JavaScript
- Backend: Python Flask
- Database: SQLite

## How to Run Locally
1. Clone the repo
   git clone https://github.com/Lazyproton/student-result-portal.git

2. Install dependencies
   pip install flask

3. Run the app
   python app.py

4. Open browser and go to
   http://localhost:5000

## Default Login Credentials
- Admin: username: admin / password: admin123
- Student: use credentials added by admin

## What I Learned
- Implementing role-based authentication using Flask sessions
- Debugging redirect logic to ensure admin and student land on 
  correct dashboards after login
- Designing a normalized SQLite schema with multiple related tables
- Building dynamic result tables with conditional styling using 
  vanilla JavaScript
