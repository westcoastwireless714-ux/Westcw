# WestCW Flask Portal

Modern Flask starter for a wireless services portal with:

- Homepage
- Login and registration
- Topup request page
- Travel eSIM page
- About Us page
- Contact Us page
- PostgreSQL-ready configuration
- Heroku deployment support

## Local setup

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
flask --app app db init
flask --app app db migrate -m "initial"
flask --app app db upgrade
python app.py
```

For quick local testing without PostgreSQL, remove the `DATABASE_URL` line from `.env` before running Flask commands. The app will fall back to `sqlite:///westcw_demo.db`.

If PowerShell blocks script execution, you have two options:

1. Use a temporary policy bypass for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

2. Skip activation and call the virtualenv executables directly:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m flask --app app db init
.venv\Scripts\python -m flask --app app db migrate -m "initial"
.venv\Scripts\python -m flask --app app db upgrade
.venv\Scripts\python app.py
```

If you want SQLite for quick local demo work, just omit `DATABASE_URL`.

## SimGuyz API setup

The app now includes a SimGuyz integration layer for topup and travel eSIM submissions.
Set these values in `.env` when you have the real API details:

```powershell
SIMGUYZ_API_BASE_URL=https://www.simguyz.com
SIMGUYZ_API_TOKEN=sg_test_xxxxx
SIMGUYZ_API_TOKEN_HEADER=Authorization
SIMGUYZ_API_TOKEN_PREFIX=Bearer
SIMGUYZ_TOPUP_PATH=/api/v1/topups
SIMGUYZ_ESIM_PATH=/api/v1/esim/orders
SIMGUYZ_API_TIMEOUT=30
```

Current integration behavior:

- Every topup and travel eSIM order is saved locally first.
- If SimGuyz API is configured, the app sends the request to the API immediately after saving.
- API success or failure is stored in the local request status fields.
- If the API is not configured yet, requests are marked `Pending API Setup`.

Current documented topup request mapping:

```json
{
  "sku": "YOUR_TOPUP_SKU",
  "account_number": "5551234567",
  "amount": 10.0,
  "external_id": "TOPUP-20260505-1234"
}
```

Current documented auth mapping:

- Header: `Authorization: Bearer sg_test_xxxxx`
- Header: `Idempotency-Key: <unique value>`

Topup response handling now reads fields such as:

- `request_id`
- `transaction_id`
- `status`
- `error.message`

Current documented travel eSIM request mapping:

```json
{
  "plan_id": "123",
  "user_id": "dealer@example.com",
  "external_id": "ESIM-20260506-1234"
}
```

Travel eSIM response handling stores and surfaces fields such as:

- `transaction_id`
- `status`
- `data.iccid`
- `data.qr_code`
- `error.message`

## Excel topup catalog

The app can now read topup products directly from:

`api_catalog_20260505_000307.xlsx`

Currently imported topup sheets:

- `TopUp`

Topup requests now store:

- imported SKU
- imported product title
- carrier from the sheet
- fixed amount or user-entered amount for variable-range products

## Travel eSIM catalog

The app also reads travel eSIM plans from:

- `Travel eSIM`
- `Travel eSIM IDs`

in `api_catalog_20260505_000307.xlsx`.

Travel eSIM orders now store:

- `client_sku`
- `plan_id`
- plan name
- country
- data allowance
- validity days
- dealer price
- `iccid`
- `qr_code`

## Admin setup

After creating a user account, promote it to admin with:

```powershell
.venv\Scripts\python -m flask --app app create-admin your@email.com
```

List users:

```powershell
.venv\Scripts\python -m flask --app app list-users
```

Reset a user's password:

```powershell
.venv\Scripts\python -m flask --app app set-password your@email.com NewPassword123
```

If you changed the models after an older database was already created, run a new migration:

```powershell
.venv\Scripts\python -m flask --app app db migrate -m "add admin and profile fields"
.venv\Scripts\python -m flask --app app db upgrade
```
"# Westcw" 
"# Westcw" 
"# Westcw" 
