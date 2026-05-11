# Email Scheduler

This project persistently polls an email inbox for new messages, 
then feeds the email content into Claude to generate Google Calendar events



# Usage
1. Clone the repository and navigate to the project directory.
2. Install the required dependencies using uv:
   ```bash
   uv sync
   ```
3. Create a copy of the .env.example file and rename it to .env. Fill in the required environment variables:
   - `ZOHO_EMAIL`: The email address to monitor for new messages.
   - `ZOHO_APP_PASSWORD`: The password for the email account.
   - `ALLOWED_SENDER`: Your API key for accessing Claude.
4. Get your google oauth credentials (You only have to do this once) by running the following command:
   ```bash
   uv run scripts/get_google_refresh_token.py
   ```
5. Fill out the follow env varables in the .env file:
   - `GOOGLE_CLIENT_ID`: Your Google API client ID.
   - `GOOGLE_CLIENT_SECRET`: Your Google API client secret.
   - `GOOGLE_REFRESH_TOKEN`: The refresh token obtained from the previous step.
6. Start the email scheduler by running:
   ```bash
   uv run emailscheduler
   ```