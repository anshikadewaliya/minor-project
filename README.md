# LNCT Bhopal Smart College Helpdesk

This project is a Flask-based college enquiry chatbot for Lakshmi Narain College of Technology (LNCT), Bhopal. It allows students to register, log in, ask questions through a dashboard, and get answers about admissions, courses, fees, scholarships, and general college information.

The system supports AI-powered responses through OpenAI or Gemini, with a fallback rule-based response system when external APIs are not available.

## About the Project

- College: Lakshmi Narain College of Technology (LNCT), Bhopal
- Location: Bhopal, Madhya Pradesh, India
- Affiliation: Rajiv Gandhi Proudyogiki Vishwavidyalaya (RGPV), Bhopal
- Official Website: https://lnct.ac.in/

## Features

- Student registration and login system
- User dashboard with quick-action cards
- Separate chat panels for:
  - Admission Info
  - Courses
  - Fee Structure
  - Scholarships
- Clear chat action to reset user conversations
- AI chatbot support for college and academic queries
- FAQ management for admin
- SQLite database for users, chat history, and FAQs
- OpenAI/Gemini API integration with fallback responses
- Admin panel for managing verified FAQ data

## Tech Stack

- Python
- Flask
- SQLite
- HTML, CSS, JavaScript
- OpenAI API / Gemini API
- Python-dotenv

## Project Structure

- app.py – main Flask application and chatbot logic
- database.py – database initialization and CRUD functions
- config.py – app configuration and environment settings
- static/css/style.css – styling for the app
- static/js/script.js – frontend interactivity and chat logic
- templates/ – HTML pages for login, dashboard, chat, and admin views
- college_chatbot.db – SQLite database file created at runtime

## Prerequisites

- Python 3.9+
- pip
- Internet access for AI API usage if enabled

## Setup Instructions

1. Open a terminal in the project folder.
2. Create a virtual environment:

   python -m venv .venv

3. Activate the virtual environment:

   Windows:
   .venv\Scripts\activate

   Linux/macOS:
   source .venv/bin/activate

4. Install dependencies:

   pip install -r requirements.txt

5. Create a .env file in the project root if you want to enable AI responses.

6. Add your API key(s):

   OPENAI_API_KEY=your_openai_key
   or
   GEMINI_API_KEY=your_gemini_key

7. Run the app:

   python app.py

8. Open the browser at:

   http://localhost:5000

## Default Admin Credentials

- Username: admin
- Password: admin123

## User Flow

1. Register a new student account.
2. Log in with your credentials.
3. Open the dashboard.
4. Choose a section such as courses, admission, fees, or scholarships.
5. Ask questions in that specific chat panel.
6. Use the Clear all chats button to reset chat history when needed.

## Admin Features

The admin account can:

- log in to the admin dashboard
- view FAQ entries
- add new FAQ questions and answers
- edit existing FAQ records
- delete FAQ records

## Chatbot Behavior

The chatbot checks for direct FAQ matches first and then uses the configured AI API to generate a response. If no API key is available, the app falls back to predefined rule-based responses for common LNCT-related questions.

## Important Notes

- For time-sensitive information such as fee changes, hostel fees, admission deadlines, and placement statistics, always verify with the official LNCT website or admission office.
- The project uses SQLite for local development and is suitable for academic/demo use.

## Contact Information

- Admission Helpline: 7440777111
- Admission Phone: 0755-6185350
- Additional Admission Phone: 0755-6685400
- Admission Email: admission@lnct.ac.in
- General Contact: 0755-6185300
- General Email: info@lnct.ac.in
- Placement Phone: 9826062730
- Placement Contact: 0755-6185341
- Placement Email: jobs@lnct.ac.in
- Official Website: https://lnct.ac.in/

## License

This project is intended for academic and college project use.
