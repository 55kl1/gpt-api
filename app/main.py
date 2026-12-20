# FastAPI 入口：路由、鉴权、推理锁、健康检查 ①
import logging              #日志模块用来记录程序运行状态与信息
import os                   #跟操作系统做交互：读写文件管理环境变量
import threading            #线程模块，实现多线程任务，让程序能够同时处理多个任务
from contextlib import asynccontextmanager                  #在这个里面导入的是用来做异步上下文管理的工具

from fastapi import Depends, FastAPI,HTTPException,Security         #搭建web服务器
from fastapi.openapi.docs import get_swagger_ui_html                #生成接口文档
from fastapi.security.api_key import APIKeyHeader                   #处理安全认证
from fastapi.staticfiles import StaticFiles                         #管理静态文件
from .model import load_generator                                   #从自己的文件里导入加载模型的逻辑
from .schemas import GenerateRequest, GenerateResponse              #定义请求与响应数据格式②

MODEL_PATH = os.environ.get("MODEL_PATH","/models")     #从环境变量读取模型路径
API_KEY = os.environ.get("API_kEY","")                  #密码
MAX_NEW_TOKENS_LIMIT = int(os.environ.get("MAX_NEW_TOKENS_LIMIT","256"))  #生成上线

logging.basicConfig(                                                #设置日志的级别为INFO，并规定日志输出格式
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("gpt-api")                                  #创建一个名为gptapi日志记录器

generator = None                                                   #把模型变量先设为空
infer_lock = threading.Lock()                                      #创建一个线程锁，防止多线程同时操作模型是发生冲突

@asynccontextmanager           #一个装饰器服务启动或关闭时如何加载和释放模型的逻辑
async def lifespan(app: FastAPI):                                 #负责生命周期，服务启动时去加载模型，关闭时释放资源
    global generator
    log.info("loading model from %s ...",MODEL_PATH)
    generator = load_generator(MODEL_PATH)                       #开机：加载模型
    log.info("model loaded, service ready")
    yield                                                        #程序停在这里，服务开始接客
    log.info("shutting down, releasing model")
    generator = None                                             #关机：释放

app = FastAPI(                                   #初始化FastAPI应用，配置标题与版本号
    title="GPT-2 Text Generation API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
)

app.mount(                                        #挂载静态文件目录，这样服务才能对外提供静态文件访问
    "/static",
    StaticFiles(directory=os.path.join(os.path.dirname(__file__),"static")),
    name="static",
)

@app.get("/docs",include_in_schema=False)   #把这个文档接口自己从生成的API文档里隐藏掉，负责界面是否干净
def custom_docs():                                #让模型实现离线访问
    return get_swagger_ui_html(                   #返回界面文档，分别传入
        openapi_url=app.openapi_url,              #接口地址
        title=app.title,                          #标题
        swagger_js_url="/static/swagger-ui-bundle.js", #本地js和css路径
        swagger_css_url="/static/swagger-ui.css",
        swagger_favicon_url="",
    )

api_key_header = APIKeyHeader(name="x-api-key",auto_error=False)  #定义了从请求头里提取X-API=Key

def check_api_key(key:str | None = Security(api_key_header)):   #校验上面的API-key值，对不上就报错401，最后返回服务状态并检查模型有没有加载成功
    if API_KEY and key !=API_KEY:
        raise HTTPException(status_code=401,detail="invalid api key")

@app.get("/healthz")
def healthz():
    return {"status": "ok", "model_loaded": generator is not None}


@app.post("/generate", response_model=GenerateResponse,
dependencies=[Depends(check_api_key)])
def generate(req: GenerateRequest):
    if generator is None:
        raise HTTPException(status_code=503, detail="model still loading, try again")
    if req.max_new_tokens > MAX_NEW_TOKENS_LIMIT:
        raise HTTPException(
            status_code=422,
            detail=f"max_new_tokens cannot exceed {MAX_NEW_TOKENS_LIMIT}",
        )
    with infer_lock:
        out = generator(
            req.prompt,
            max_new_tokens=req.max_new_tokens,
            do_sample=req.temperature > 0,
            temperature=max(req.temperature, 0.01),
            top_k=req.top_k,
            pad_token_id=50256,
        )
    return GenerateResponse(text=out[0]["generated_text"])