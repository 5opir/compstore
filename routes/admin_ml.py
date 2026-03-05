from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer
from ml_system import MLDataManager

router = APIRouter(prefix="/admin/ml", tags=["Admin ML"])  # ← КЛЮЧЕВОЕ!
security = HTTPBearer()
ml_manager = MLDataManager("compstore.db")


@router.post("/populate-experimental-data")
async def admin_populate_ml_data(token: str = Depends(security)):
    """
    🚀 **ML Migration** - Заполнить денормализованную таблицу для ML

    <button onclick="fetch('/admin/ml/populate-experimental-data', {method:'POST', headers:{'Authorization':'Bearer '+localStorage.getItem('auth_token')||''}}).then(r=>r.json()).then(d=>alert('✅'+JSON.stringify(d,null,2))).catch(e=>alert('❌'+e))"
    style="background:#28a745;color:white;padding:12px 24px;border:none;border-radius:6px;font-size:16px;font-weight:bold;cursor:pointer;box-shadow:0 4px 12px rgba(0,0,0,0.2)">
    🛠️ Запустить ML Migration
    </button>
    """
    stats = ml_manager.populate_denorm_table()
    return {
        "status": "success",
        "message": "Денормализованные ML-данные успешно созданы!",
        "stats": stats
    }