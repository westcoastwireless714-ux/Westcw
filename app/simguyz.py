import json
import uuid
from urllib import error, request


class SimGuyzClient:
    def __init__(self, config):
        self.base_url = config.get("SIMGUYZ_API_BASE_URL", "").rstrip("/")
        self.token = config.get("SIMGUYZ_API_TOKEN", "").strip()
        self.token_header = config.get("SIMGUYZ_API_TOKEN_HEADER", "Authorization")
        self.token_prefix = config.get("SIMGUYZ_API_TOKEN_PREFIX", "Bearer ")
        self.topup_path = config.get("SIMGUYZ_TOPUP_PATH", "/api/topups")
        self.activation_path = config.get("SIMGUYZ_ACTIVATION_PATH", "/api/activations")
        self.esim_path = config.get("SIMGUYZ_ESIM_PATH", "/api/v1/esim/orders")
        self.timeout = int(config.get("SIMGUYZ_API_TIMEOUT", 30))

    @property
    def is_configured(self):
        return bool(self.base_url and self.token)

    def submit_topup(self, topup_request):
        payload = {
            "sku": topup_request.product_sku,
            "account_number": topup_request.phone_number,
            "amount": float(topup_request.amount),
            "external_id": topup_request.reference,
        }
        return self._post(self.topup_path, payload)

    def submit_activation(self, activation_request):
        payload = {
            "service_type": activation_request.service_type,
            "customer_name": activation_request.customer_name,
            "phone_number": activation_request.phone_number,
            "sim_number": activation_request.sim_number,
            "plan_name": activation_request.plan_name,
            "dealer": {
                "full_name": activation_request.user.full_name,
                "email": activation_request.user.email,
                "company_name": activation_request.user.company_name or "",
                "store_name": activation_request.user.store_name or "",
            },
        }
        return self._post(self.activation_path, payload)

    def submit_esim(self, esim_order):
        payload = {
            "plan_id": esim_order.plan_id,
            "user_id": esim_order.user_identifier,
            "external_id": esim_order.reference,
        }
        return self._post(self.esim_path, payload)

    def _post(self, path, payload):
        if not self.is_configured:
            raise RuntimeError("SimGuyz API is not configured.")

        normalized_path = path if path.startswith("/") else f"/{path}"
        api_url = f"{self.base_url}{normalized_path}"
        headers = {
            "Content-Type": "application/json",
            self.token_header: self._auth_header_value(),
            "Idempotency-Key": str(uuid.uuid4()),
        }
        body = json.dumps(payload).encode("utf-8")
        api_request = request.Request(api_url, data=body, headers=headers, method="POST")

        try:
            with request.urlopen(api_request, timeout=self.timeout) as response:
                response_body = response.read().decode("utf-8")
                return self._normalize_response(response_body, response.status)
        except error.HTTPError as exc:
            response_body = exc.read().decode("utf-8", errors="replace")
            return self._normalize_response(response_body, exc.code, ok=False)
        except error.URLError as exc:
            raise RuntimeError(f"Network error while calling SimGuyz API: {exc.reason}") from exc

    @staticmethod
    def _normalize_response(response_body, status_code, ok=True):
        parsed = None
        try:
            parsed = json.loads(response_body) if response_body else {}
        except json.JSONDecodeError:
            parsed = {"raw": response_body}

        if isinstance(parsed, dict):
            external_id = (
                parsed.get("id")
                or parsed.get("reference")
                or parsed.get("transaction_id")
                or parsed.get("request_id")
            )
            data = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
            provider_status = (
                parsed.get("status")
                or parsed.get("message")
                or ("success" if ok else "error")
            )
            provider_error = None
            if isinstance(parsed.get("error"), dict):
                provider_error = (
                    parsed["error"].get("message")
                    or parsed["error"].get("code")
                )
            qr_code = data.get("qr_code")
            iccid = data.get("iccid")
        else:
            external_id = None
            provider_status = "success" if ok else "error"
            provider_error = None
            qr_code = None
            iccid = None

        return {
            "ok": ok and 200 <= status_code < 300,
            "status_code": status_code,
            "external_id": external_id,
            "provider_status": str(provider_status),
            "provider_error": provider_error,
            "qr_code": qr_code,
            "iccid": iccid,
            "response_text": response_body[:4000],
            "response_json": parsed,
        }

    def _auth_header_value(self):
        prefix = f"{self.token_prefix} " if self.token_prefix and not self.token_prefix.endswith(" ") else self.token_prefix
        return f"{prefix}{self.token}".strip()
