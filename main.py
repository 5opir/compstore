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

app = FastAPI(
    title="CompStore API",
    description="API для магазина компьютерных комплектующих с корзиной и веб-интерфейсом",
    version="2.0"
)

# Подключаем статические файлы (если понадобятся)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Создаем таблицы при запуске
@app.on_event("startup")
def on_startup():
    create_db_and_tables()

# Регистрируем API маршруты
app.include_router(user_router, prefix="/api/users")
app.include_router(motherboard_router, prefix="/api/motherboards")
app.include_router(processor_router, prefix="/api/processors")
app.include_router(graphics_card_router, prefix="/api/graphics_cards")
app.include_router(computer_router, prefix="/api/computers")
app.include_router(cart_router, prefix="/api/cart")

# Регистрируем веб-маршруты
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