# 模型加载（transformers pipeline）
from transformers import pipeline

def load_generator(model_path:str):
    """加载GPT-2中文注释版权重。device=-1=cpu"""
    return pipeline(
        "text-generation",
        model=model_path,
        tokenizer=model_path,
        device=-1,
    )