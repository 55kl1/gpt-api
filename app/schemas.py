# 请求/响应的数据校验（Pydantic）
from pydantic import BaseModel,Field  #从pydantic库取两个工具，模具与规则器

class GenerateRequest(BaseModel): #定义请求格式，继承basemodel自动获得校验能力
    """请求体：FastAPI自动效验，不合规直接返回422，不进业务代码。"""
    prompt: str = Field(min_length=1,max_length=2000)  #prompt必须是1-2000字，字符串
    max_new_tokens: int= Field(default=64,ge=1) #生成的新词元
    temperature: float = Field(default=0.8,ge=0,le=2) #每次说最稳的下一句的程度
    top_k: int = Field(default=50,ge=1) #从概率最高的50个字里选词

class GenerateResponse(BaseModel): #定义返回格式字符串
    text: str