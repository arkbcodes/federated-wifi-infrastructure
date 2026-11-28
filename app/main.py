from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from decimal import Decimal
import jwt

SECRET_KEY = "CHANGE_ME_IN_PRODUCTION_ENV"
ALGORITHM = "HS256"

app = FastAPI(title="Federated Public Wi-Fi Core API", version="1.0.0")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class QuotaRechargeRequest(BaseModel):
    user_id: str
    ap_id: str
    amount_inr: Decimal = Field(..., gt=0)
    mb_purchased: int = Field(..., gt=0)

class LedgerEntry(BaseModel):
    tx_id: str
    user_id: str
    ap_id: str
    merchant_share: Decimal
    platform_fee: Decimal
    timestamp: datetime

def verify_token(token: str = Depends(oauth2_scheme)) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token")

def require_role(required_role: str):
    def role_checker(user: dict = Depends(verify_token)):
        if user.get("role") != required_role:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient privileges")
        return user
    return role_checker

@app.post("/api/v1/ledger/reconcile", response_model=LedgerEntry)
def reconcile_quota_payment(req: QuotaRechargeRequest, user: dict = Depends(require_role("network_operator"))):
    """Automates merchant payout splits and user quota accounting with exact Decimal precision."""
    platform_fee = (req.amount_inr * Decimal("0.10")).quantize(Decimal("0.01"))
    merchant_share = req.amount_inr - platform_fee
    
    return LedgerEntry(
        tx_id=f"TXN-{int(datetime.now(timezone.utc).timestamp())}",
        user_id=req.user_id,
        ap_id=req.ap_id,
        merchant_share=merchant_share,
        platform_fee=platform_fee,
        timestamp=datetime.now(timezone.utc)
    )
