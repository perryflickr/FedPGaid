"""
测试轻量级版本 - 排除重型 ML 库
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

app = FastAPI(title="FedIPR Lite")

# 添加 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 简单的健康检查端点
@app.get("/api/v1/health")
async def health_check():
    return {"status": "healthy", "timestamp": "2025-10-16", "version": "1.0.0"}

# 模拟登录端点
@app.post("/api/v1/auth/login")
async def login(request: dict):
    return {
        "success": True,
        "message": "登录成功（轻量级版本）",
        "user": {
            "user_id": "test_user",
            "username": request.get("username", "test"),
            "email": "test@example.com",
            "role": "client"
        }
    }

@app.get("/")
async def root():
    return JSONResponse(content={"message": "FedIPR 轻量级版本运行中"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")