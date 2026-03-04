from django.shortcuts import render
from .serializers import OrgSerializer, InformationSerializer,MonthPieSerializer
from .models import Org, Information
from rest_framework import viewsets, permissions
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.authentication import TokenAuthentication
from rest_framework.views import APIView
import requests
import json
import re
from readability.readability import Document
from typing import List, Dict, Any
import csv
import io
from datetime import datetime
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import TruncMonth
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.pagination import PageNumberPagination
from rest_framework import status


from simpleserver.settings import (
    REQUESTS_URL,
    CHAT_TOKEN,
    FSAT_TEST_PAPER_URL,
    FSAT_TEST_PAPER_TOKEN,
)
import logging
logger = logging.getLogger(__name__)




class OrgViewSet(viewsets.ModelViewSet):
    queryset = Org.objects.all()
    serializer_class = OrgSerializer
    authentication_classes = []   # 关闭 JWT
    permission_classes = [permissions.AllowAny]  # 明确允许所有访问

class InformationViewSet(viewsets.ModelViewSet):
    class CustomPagination(PageNumberPagination):
        page_query_param = 'p'          # 页码参数名
        page_size_query_param = 'size'  # 每页条数参数名
        page_size = 10 
        max_page_size = 500
    
    queryset = Information.objects.all()
    serializer_class = InformationSerializer
    authentication_classes = []   # 关闭 JWT
    permission_classes = [permissions.AllowAny]  # 明确允许所有访问
    pagination_class = CustomPagination

class OneChatFast:
    def __init__(self, prompt_text):
        self.prompt_text = prompt_text

    def post(self, time_out=60):
        # pdb.set_trace()
        prompt_text = self.prompt_text
        # 设置HTTP请求头
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + FSAT_TEST_PAPER_TOKEN,
        }

        # 设置请求数据
        data = {
            "model": "qwen-max",
            "messages": prompt_text,
            "temperature": 0.3,
            "top_p": 1,
            "repetition_penalty": 1.05,
            "max_tokens": 8000,
        }

        # 发送HTTP请求
        response = requests.post(
            url=FSAT_TEST_PAPER_URL,
            headers=headers,
            data=json.dumps(data),
            stream=True,
            timeout=time_out,
        )

        return response.json()
    


class OneChatDsR1:
    def __init__(self, prompt_text, model="qwen3-next-80b-a3b-instruct", time_out=60):
        self.prompt_text = prompt_text
        self.model = model
        self.time_out = time_out

    def post(self):
        prompt_text = self.prompt_text
        # 设置HTTP请求头
        headers = {
            "Content-Type": "application/json",
            "Authorization": CHAT_TOKEN,
        }

        # 设置请求数据
        data = {
            "model": self.model,
            # "model": "qwen-plus-2025-09-11",
            # "model": "qwen38",
            # "model": "Qwen2.5-32B-Instruct-GPTQ-Int4",
            # "model": "deepseek-reasoner",
            # "model": "qwen2.5-72b-instruct",
            "messages": prompt_text,
            "temperature": 0.1,
            "top_p": 0.5,
            "repetition_penalty": 1.05,
            "max_tokens": 8000,
        }

        # 发送HTTP请求
        response = requests.post(
            url=REQUESTS_URL,
            # url="http://192.168.50.20:9997/v1/chat/completions",
            headers=headers,
            data=json.dumps(data),
            stream=True,
            timeout=self.time_out,
        )
        if response.status_code != 200:
            return {"error": "请求失败"}

        return response.json()
    

def api_exposure_platform(url : str) -> dict:
    """调用接口，获取曝光台网页内容"""
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    doc = Document(resp.text)
    text = re.sub(r'<[^>]+>', '', doc.summary(html_partial=True))
    system = """
### 背景
你是一个资深的法律法规专家，精通中国的法律法规政策。你需要根据用户提供的网页内容，提取出其中的法律法规信息，并判断其违反的法律法规，归类到反贪，违纪，中央八大项之中，并以结构化的JSON格式返回。

### 要求

- 不对网页内容进行任何修改,补充或删减
- 只提取与法律法规相关的信息
- 时间格式统一为“YYYY-MM”或“YYYY-MM-DD”

### 响应格式
响应示例：
{
    "1":{
        "name": "郝卫国",
        "time": "2025-6",
        "text": " 市城市管理和综合执法局市容秩序管理处原处长郝卫国违规收受可能影响公正执行公务的礼品、违规接受宴请、由他人支付应由个人支付费用等问题。2018年至2024年，郝卫国任市城市管理和综合执法局环境卫生管理处副处长和市容秩序管理处副处长、处长期间，多次在春节、中秋等节日期间，收受管理和服务对象所送高档烟酒、超市购物卡等财物；违规接受私营企业主宴请。2021年9月，郝卫国要求私营企业主提供一辆商务车及司机接送其往返老家，期间租车费、油费、过路费均由私营企业主支付。郝卫国还存在其他严重违纪违法问题。2025年6月，郝卫国被开除党籍、开除公职，涉嫌犯罪问题被移送检察机关依法审查起诉。",
        "org_name":"中央八大项（选择归类）" 
    }
}

请你从以下选项中选择最合适的归类：
- 反贪
- 违纪
- 中央八大项
- 改进调查研究
- 精简会议活动
- 精简文件简报
- 规范出访活动
- 改进警卫工作
- 改进新闻报道
- 严格文稿发表
- 厉行勤俭节约
### 注意
- org_name 字段必须从（反贪, 违纪, 中央八大项）中选择一个最合适的归类,不得为空或自定义。
- 如果他违反了中央八大项，请务必从（改进调查研究, 精简会议活动, 精简文件简报, 规范出访活动, 改进警卫工作, 改进新闻报道, 严格文稿发表, 厉行勤俭节约）八个选项中选择一个最合适的归类。如果他没有违反中央八大项，请从“反贪”和“违纪”中选择一个最合适的归类。
- 若正文中没有提及时间，则提取链接发布时间作为时间字段。

### 技术要求
- 返回纯JSON，不含任何额外文本或代码块标记
- 确保JSON格式正确，无多余空格、换行或转义错误

"""
    prompt_text = [
        {"role": "system", "content": f"{system}"},
        {"role": "user", "content": f"{text}"},
    ]

    result = OneChatDsR1(prompt_text=prompt_text).post()
    content = result
    content = result["choices"][0]["message"]["content"]
    if "```json" in content:
        content = re.sub("\n\s+", "", content)
        content = content.replace("\n", "")
        content = re.findall("```json(.*)```", content)[0]

    content = json.loads(content)
    return content
class ExposurePlatformProcessorAPIView(APIView):
    """
    POST 上传 csv → 解析链接 → 调用 LLM → 入库
    """

    def post(self, request, *args, **kwargs):
        csv_file = request.FILES.get("csv_file")
        if not csv_file:
            return Response({"detail": "缺少 csv_file 参数"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # 兼容中文编码
            content = csv_file.read().decode("utf-8-sig")
        except Exception as e:
            return Response({"detail": f"文件解码失败: {e}"}, status=status.HTTP_400_BAD_REQUEST)

        # 1. 正则提取 url
        pattern = re.compile(r"https://xian\.qinfeng\.gov\.cn/info/\d+/\d+\.htm")
        urls = list(set(pattern.findall(content)))   # 去重
        if not urls:
            return Response({"detail": "未匹配到任何曝光台链接"}, status=status.HTTP_400_BAD_REQUEST)

        # 2. 逐条调用 + 入库
        success, fail = 0, 0
        for url in urls:
            try:
                data: dict = api_exposure_platform(url)
                self._save_json_to_db(data)
                success += 1
            except Exception as e:
                fail += 1
                # 可记录 logger
                logger.error(f"[ERROR] url={url}  error={e}")

        return Response(
            {"total": len(urls), "success": success, "fail": fail},
            status=status.HTTP_200_OK
        )

    # ---------------- 私有 ----------------

    @staticmethod
    def _save_json_to_db(data: dict):
        """
        将 LLM 返回的 JSON 写入 Org & Information
        data 格式: {"1": {...}, "2": {...}, ...}
        """
        for _, item in data.items():
            org = Org.objects.filter(name=item.get("org_name")).first()

            # 时间字段解析
            time_str = item.get("time")
            time_date = None
            if time_str:
                try:
                    if time_str.count("-") == 1:
                        time_date = datetime.strptime(time_str, "%Y-%m").date()
                    else:
                        time_date = datetime.strptime(time_str, "%Y-%m-%d").date()
                except Exception:
                    pass

            Information.objects.create(
                name=item.get("name"),
                time=time_date,
                text=item.get("text", "")[:30000],
                org_id=org
            )


class MonthPieChartView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = MonthPieSerializer

    def get_queryset(self):
        qs = (Information.objects
              .filter(time__isnull=False)
              .annotate(month=TruncMonth('time'))
              .values('month')
              .annotate(value=Count('id'))
              .order_by('month'))
        return [{'label': m['month'].strftime('%Y-%m'), 'value': m['value']} for m in qs]


class ClassificationChartView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = MonthPieSerializer   # 复用同一个序列化器，只认 label/value

    def get_queryset(self):
        qs = (Information.objects
              .filter(org_id__isnull=False)
              .values('org_id__name')
              .annotate(value=Count('id'))
              .order_by('org_id__name'))
        return [{'label': m['org_id__name'], 'value': m['value']} for m in qs]