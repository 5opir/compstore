# main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from database.connection import create_db_and_tables
from routes.users import user_router
from routes.motherboards import motherboard_router
from routes.processors import processor_router
from routes.graphics_cards import graphics_card_router
from routes.computers import computer_router
from routes.cart import cart_router
from routes.web import web_router
from routes.interactions import interaction_router
from routes.recommendations import recommendation_router
from routes.admin import admin_router
from routes.admin_api import admin_api_router

app = FastAPI(
    title="CompStore",
    description="Простенький, но прикольненький"
)
# Создание таблицы при запуске
@app.on_event("startup")
def on_startup():
    create_db_and_tables()
# Регистрация маршрутов
app.include_router(user_router, prefix="/api/users")
app.include_router(motherboard_router, prefix="/api/motherboards")
app.include_router(processor_router, prefix="/api/processors")
app.include_router(graphics_card_router, prefix="/api/graphics_cards")
app.include_router(computer_router, prefix="/api/computers")
app.include_router(cart_router, prefix="/api/cart")
app.include_router(recommendation_router, prefix="/api/recommendations")
app.include_router(interaction_router, prefix="/api/interactions")
# Регистрация админ-API маршрутов
app.include_router(admin_api_router)  # Префикс /api/admin уже внутри роутера
# Регистрация админ-маршрутов (ДО web_router!)
app.include_router(admin_router, prefix="/web")
# Регистрация веб-маршрутов
app.include_router(web_router, prefix="/web")
@app.get("/")
async def root():
    return {
        "message": "Добро пожаловать в CompStore API v2.0!",
        "endpoints": {
            "api_docs": "/docs",
            "web_interface": "/web",
            "api_users": "/api/users",
            "api_motherboards": "/api/motherboards",
            "api_processors": "/api/processors",
            "api_graphics_cards": "/api/graphics_cards",
            "api_computers": "/api/computers",
            "api_cart": "/api/cart"
        }
    }
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)