from django.shortcuts import render

from .serializers import OrgSerializer, InformationSerializer, MonthPieSerializer
from .models import Org, Information
from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError, NotFound
from django.core.exceptions import ObjectDoesNotExist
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

from simpleserver.settings import (
    REQUESTS_URL,
    CHAT_TOKEN,
    FSAT_TEST_PAPER_URL,
    FSAT_TEST_PAPER_TOKEN,
)
import logging

logger = logging.getLogger(__name__)


# ==================== 统一响应格式 ====================

def success_response(data=None, message="操作成功", code=200):
    """统一成功响应格式"""
    return Response({
        "code": code,
        "success": True,
        "message": message,
        "data": data
    }, status=code)


def error_response(message="操作失败", code=400, errors=None):
    """统一错误响应格式"""
    response_data = {
        "code": code,
        "success": False,
        "message": message
    }
    if errors:
        response_data["errors"] = errors
    return Response(response_data, status=code)


# ==================== 组织架构视图 ====================

class OrgViewSet(viewsets.ModelViewSet):
    """
    组织架构管理接口
    
    状态码说明：
    - 200: 查询成功
    - 201: 创建成功
    - 204: 删除成功（无返回体）
    - 400: 请求参数错误
    - 404: 资源不存在
    - 500: 服务器内部错误
    """
    queryset = Org.objects.all()
    serializer_class = OrgSerializer
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def list(self, request, *args, **kwargs):
        """GET /org/ - 获取组织列表"""
        try:
            queryset = self.get_queryset()
            serializer = self.get_serializer(queryset, many=True)
            return success_response(
                data=serializer.data,
                message="获取组织列表成功",
                code=status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f"[ERROR] 获取组织列表失败: {e}")
            return error_response(
                message="获取组织列表失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def create(self, request, *args, **kwargs):
        """POST /org/ - 创建组织"""
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return success_response(
                    data=serializer.data,
                    message="组织创建成功",
                    code=status.HTTP_201_CREATED
                )
            return error_response(
                message="参数校验失败",
                code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors
            )
        except Exception as e:
            logger.error(f"[ERROR] 创建组织失败: {e}")
            return error_response(
                message="创建组织失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def retrieve(self, request, *args, **kwargs):
        """GET /org/{id}/ - 获取组织详情"""
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            return success_response(
                data=serializer.data,
                message="获取组织详情成功",
                code=status.HTTP_200_OK
            )
        except ObjectDoesNotExist:
            return error_response(
                message="组织不存在",
                code=status.HTTP_404_NOT_FOUND,
                errors={"id": "指定的组织ID不存在"}
            )
        except Exception as e:
            logger.error(f"[ERROR] 获取组织详情失败: {e}")
            return error_response(
                message="获取组织详情失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def update(self, request, *args, **kwargs):
        """PUT /org/{id}/ - 更新组织"""
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return success_response(
                    data=serializer.data,
                    message="组织更新成功",
                    code=status.HTTP_200_OK
                )
            return error_response(
                message="参数校验失败",
                code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors
            )
        except ObjectDoesNotExist:
            return error_response(
                message="组织不存在",
                code=status.HTTP_404_NOT_FOUND,
                errors={"id": "指定的组织ID不存在"}
            )
        except Exception as e:
            logger.error(f"[ERROR] 更新组织失败: {e}")
            return error_response(
                message="更新组织失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def destroy(self, request, *args, **kwargs):
        """DELETE /org/{id}/ - 删除组织"""
        try:
            instance = self.get_object()
            # 检查是否有子组织
            children_count = Org.objects.filter(parent=instance).count()
            if children_count > 0:
                return error_response(
                    message="删除失败，该组织下存在子组织",
                    code=status.HTTP_400_BAD_REQUEST,
                    errors={"children": f"该组织下有 {children_count} 个子组织，请先删除子组织"}
                )
            # 检查是否有关联案例
            info_count = Information.objects.filter(org_id=instance).count()
            if info_count > 0:
                return error_response(
                    message="删除失败，该组织下存在关联案例",
                    code=status.HTTP_400_BAD_REQUEST,
                    errors={"informations": f"该组织下有 {info_count} 个关联案例，请先处理案例"}
                )
            instance.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except ObjectDoesNotExist:
            return error_response(
                message="组织不存在",
                code=status.HTTP_404_NOT_FOUND,
                errors={"id": "指定的组织ID不存在"}
            )
        except Exception as e:
            logger.error(f"[ERROR] 删除组织失败: {e}")
            return error_response(
                message="删除组织失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )


# ==================== 案例信息视图 ====================

class InformationViewSet(viewsets.ModelViewSet):
    """
    案例信息管理接口
    
    状态码说明：
    - 200: 查询成功
    - 201: 创建成功
    - 204: 删除成功（无返回体）
    - 400: 请求参数错误
    - 404: 资源不存在
    - 500: 服务器内部错误
    """
    class CustomPagination(PageNumberPagination):
        page_query_param = 'p'
        page_size_query_param = 'size'
        page_size = 10
        max_page_size = 500

    queryset = Information.objects.all()
    serializer_class = InformationSerializer
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    pagination_class = CustomPagination

    def list(self, request, *args, **kwargs):
        """GET /information/ - 获取案例列表"""
        try:
            queryset = self.filter_queryset(self.get_queryset())
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return success_response(
                    data={
                        "results": serializer.data,
                        "pagination": {
                            "page": self.paginator.page.number,
                            "size": self.paginator.page.paginator.per_page,
                            "total": self.paginator.page.paginator.count,
                            "pages": self.paginator.page.paginator.num_pages
                        }
                    },
                    message="获取案例列表成功",
                    code=status.HTTP_200_OK
                )
            serializer = self.get_serializer(queryset, many=True)
            return success_response(
                data=serializer.data,
                message="获取案例列表成功",
                code=status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f"[ERROR] 获取案例列表失败: {e}")
            return error_response(
                message="获取案例列表失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def create(self, request, *args, **kwargs):
        """POST /information/ - 创建案例"""
        try:
            # 验证 org_id 是否存在
            org_id = request.data.get('org_id')
            if org_id:
                try:
                    Org.objects.get(id=org_id)
                except ObjectDoesNotExist:
                    return error_response(
                        message="所属组织不存在",
                        code=status.HTTP_400_BAD_REQUEST,
                        errors={"org_id": f"ID为 {org_id} 的组织不存在"}
                    )
            
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return success_response(
                    data=serializer.data,
                    message="案例创建成功",
                    code=status.HTTP_201_CREATED
                )
            return error_response(
                message="参数校验失败",
                code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors
            )
        except Exception as e:
            logger.error(f"[ERROR] 创建案例失败: {e}")
            return error_response(
                message="创建案例失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def retrieve(self, request, *args, **kwargs):
        """GET /information/{id}/ - 获取案例详情"""
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            return success_response(
                data=serializer.data,
                message="获取案例详情成功",
                code=status.HTTP_200_OK
            )
        except ObjectDoesNotExist:
            return error_response(
                message="案例不存在",
                code=status.HTTP_404_NOT_FOUND,
                errors={"id": "指定的案例ID不存在"}
            )
        except Exception as e:
            logger.error(f"[ERROR] 获取案例详情失败: {e}")
            return error_response(
                message="获取案例详情失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def update(self, request, *args, **kwargs):
        """PUT /information/{id}/ - 更新案例"""
        try:
            instance = self.get_object()
            
            # 验证 org_id 是否存在
            org_id = request.data.get('org_id')
            if org_id:
                try:
                    Org.objects.get(id=org_id)
                except ObjectDoesNotExist:
                    return error_response(
                        message="所属组织不存在",
                        code=status.HTTP_400_BAD_REQUEST,
                        errors={"org_id": f"ID为 {org_id} 的组织不存在"}
                    )
            
            serializer = self.get_serializer(instance, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return success_response(
                    data=serializer.data,
                    message="案例更新成功",
                    code=status.HTTP_200_OK
                )
            return error_response(
                message="参数校验失败",
                code=status.HTTP_400_BAD_REQUEST,
                errors=serializer.errors
            )
        except ObjectDoesNotExist:
            return error_response(
                message="案例不存在",
                code=status.HTTP_404_NOT_FOUND,
                errors={"id": "指定的案例ID不存在"}
            )
        except Exception as e:
            logger.error(f"[ERROR] 更新案例失败: {e}")
            return error_response(
                message="更新案例失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )

    def destroy(self, request, *args, **kwargs):
        """DELETE /information/{id}/ - 删除案例"""
        try:
            instance = self.get_object()
            instance.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except ObjectDoesNotExist:
            return error_response(
                message="案例不存在",
                code=status.HTTP_404_NOT_FOUND,
                errors={"id": "指定的案例ID不存在"}
            )
        except Exception as e:
            logger.error(f"[ERROR] 删除案例失败: {e}")
            return error_response(
                message="删除案例失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )


# ==================== AI 服务类 ====================

class OneChatFast:
    def __init__(self, prompt_text):
        self.prompt_text = prompt_text

    def post(self, time_out=60):
        prompt_text = self.prompt_text
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + FSAT_TEST_PAPER_TOKEN,
        }
        data = {
            "model": "qwen-max",
            "messages": prompt_text,
            "temperature": 0.3,
            "top_p": 1,
            "repetition_penalty": 1.05,
            "max_tokens": 8000,
        }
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
        headers = {
            "Content-Type": "application/json",
            "Authorization": CHAT_TOKEN,
        }
        data = {
            "model": self.model,
            "messages": prompt_text,
            "temperature": 0.1,
            "top_p": 0.5,
            "repetition_penalty": 1.05,
            "max_tokens": 8000,
        }
        response = requests.post(
            url=REQUESTS_URL,
            headers=headers,
            data=json.dumps(data),
            stream=True,
            timeout=self.time_out,
        )
        if response.status_code != 200:
            return {"error": "请求失败", "status_code": response.status_code}
        return response.json()


def api_exposure_platform(url: str) -> dict:
    """调用接口，获取曝光台网页内容"""
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        raise Exception("网页请求超时")
    except requests.exceptions.RequestException as e:
        raise Exception(f"网页请求失败: {str(e)}")
    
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
        "text": "案情描述...",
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
    
    if "error" in result:
        raise Exception(f"AI服务请求失败: {result.get('error')}")
    
    if "choices" not in result:
        raise Exception("AI服务返回格式错误")
    
    content = result["choices"][0]["message"]["content"]
    if "```json" in content:
        content = re.sub("\n\s+", "", content)
        content = content.replace("\n", "")
        content = re.findall("```json(.*)```", content)[0]

    try:
        content = json.loads(content)
    except json.JSONDecodeError as e:
        raise Exception(f"JSON解析失败: {str(e)}")
    
    return content


# ==================== 批量处理接口 ====================

class ExposurePlatformProcessorAPIView(APIView):
    """
    批量处理曝光台链接接口
    
    状态码说明：
    - 200: 处理成功（可能有部分失败）
    - 400: 请求参数错误（缺少文件、格式错误、未匹配到链接）
    - 500: 服务器内部错误或AI服务错误
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        # 1. 检查文件
        csv_file = request.FILES.get("csv_file")
        if not csv_file:
            return error_response(
                message="缺少必要参数",
                code=status.HTTP_400_BAD_REQUEST,
                errors={"csv_file": "请上传csv_file文件"}
            )

        # 2. 检查文件类型
        if not csv_file.name.endswith('.csv'):
            return error_response(
                message="文件格式错误",
                code=status.HTTP_400_BAD_REQUEST,
                errors={"csv_file": "仅支持CSV格式文件"}
            )

        # 3. 解码文件内容
        try:
            content = csv_file.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            return error_response(
                message="文件解码失败",
                code=status.HTTP_400_BAD_REQUEST,
                errors={"csv_file": "文件编码错误，请使用UTF-8编码"}
            )
        except Exception as e:
            return error_response(
                message="文件读取失败",
                code=status.HTTP_400_BAD_REQUEST,
                errors={"csv_file": str(e)}
            )

        # 4. 提取URL
        pattern = re.compile(r"https://xian\.qinfeng\.gov\.cn/info/\d+/\d+\.htm")
        urls = list(set(pattern.findall(content)))
        
        if not urls:
            return error_response(
                message="未匹配到有效链接",
                code=status.HTTP_400_BAD_REQUEST,
                errors={"csv_file": "文件中未找到符合格式的曝光台链接（https://xian.qinfeng.gov.cn/info/数字/数字.htm）"}
            )

        # 5. 逐条处理
        success_urls = []
        failed_urls = []
        
        for url in urls:
            try:
                data: dict = api_exposure_platform(url)
                self._save_json_to_db(data)
                success_urls.append(url)
            except Exception as e:
                failed_urls.append({"url": url, "error": str(e)})
                logger.error(f"[ERROR] 处理URL失败: url={url}, error={e}")

        # 6. 返回结果
        total = len(urls)
        success = len(success_urls)
        fail = len(failed_urls)
        
        response_data = {
            "total": total,
            "success": success,
            "fail": fail,
            "success_rate": f"{(success/total*100):.1f}%" if total > 0 else "0%"
        }
        
        if failed_urls:
            response_data["failed_details"] = failed_urls[:10]  # 最多显示10条失败详情
            if len(failed_urls) > 10:
                response_data["failed_details_note"] = f"还有 {len(failed_urls) - 10} 条失败记录未显示"

        # 全部成功返回 200，部分失败也返回 200 但包含失败详情
        # 全部失败返回 500
        if fail == total:
            return error_response(
                message="所有链接处理失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors=response_data
            )
        
        return success_response(
            data=response_data,
            message=f"处理完成，成功 {success}/{total}",
            code=status.HTTP_200_OK
        )

    @staticmethod
    def _save_json_to_db(data: dict):
        """将LLM返回的JSON写入数据库"""
        for _, item in data.items():
            org_name = item.get("org_name")
            org = None
            
            if org_name:
                org = Org.objects.filter(name=org_name).first()
                if not org:
                    logger.warning(f"[WARN] 未找到分类 '{org_name}'，案例将无分类关联")

            # 时间字段解析
            time_str = item.get("time")
            time_date = None
            if time_str:
                try:
                    if time_str.count("-") == 1:
                        time_date = datetime.strptime(time_str, "%Y-%m").date()
                    else:
                        time_date = datetime.strptime(time_str, "%Y-%m-%d").date()
                except ValueError as e:
                    logger.warning(f"[WARN] 时间解析失败: {time_str}, error: {e}")

            # 创建案例
            try:
                Information.objects.create(
                    name=item.get("name"),
                    time=time_date,
                    text=item.get("text", "")[:30000],
                    org_id=org
                )
            except Exception as e:
                logger.error(f"[ERROR] 保存案例失败: {e}")
                raise


# ==================== 统计接口 ====================

class MonthPieChartView(APIView):
    """
    月度趋势统计接口
    
    状态码说明：
    - 200: 查询成功
    - 500: 服务器内部错误
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        try:
            qs = (Information.objects
                  .filter(time__isnull=False)
                  .annotate(month=TruncMonth('time'))
                  .values('month')
                  .annotate(value=Count('id'))
                  .order_by('month'))
            
            data = [{'label': m['month'].strftime('%Y-%m'), 'value': m['value']} for m in qs]
            
            return success_response(
                data=data,
                message="获取月度统计成功",
                code=status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f"[ERROR] 获取月度统计失败: {e}")
            return error_response(
                message="获取月度统计失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )


class ClassificationChartView(APIView):
    """
    分类占比统计接口
    
    状态码说明：
    - 200: 查询成功
    - 500: 服务器内部错误
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        try:
            qs = (Information.objects
                  .filter(org_id__isnull=False)
                  .values('org_id__name')
                  .annotate(value=Count('id'))
                  .order_by('org_id__name'))
            
            data = [{'label': m['org_id__name'], 'value': m['value']} for m in qs]
            
            return success_response(
                data=data,
                message="获取分类统计成功",
                code=status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f"[ERROR] 获取分类统计失败: {e}")
            return error_response(
                message="获取分类统计失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )


# ==================== 智能问答接口 ====================

class ChatAPIView(APIView):
    """
    智能问答接口
    
    支持问答类型：
    - 案例查询: "张三有什么案例？"
    - 统计查询: "反贪案例有多少条？"
    - 时间查询: "2024年有哪些案例？"
    - 综合问答: "北京和上海的案例对比"
    - 一般闲聊: "你好"
    
    状态码说明：
    - 200: 回答成功
    - 400: 请求参数错误
    - 500: 服务器内部错误
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        question = request.data.get('question', '').strip()
        
        if not question:
            return error_response(
                message="缺少必要参数",
                code=status.HTTP_400_BAD_REQUEST,
                errors={"question": "请提供 question 参数"}
            )
        
        try:
            # 1. 让 AI 理解问题意图
            intent_result = self._analyze_intent(question)
            intent_type = intent_result.get('type', 'general')
            
            # 2. 根据意图执行不同操作
            query_data = None
            answer = ""
            
            if intent_type == 'case_analysis':
                # 案情分析：直接调用 AI 分析案情
                analysis_result = self._analyze_case(intent_result.get('case_text', question))
                answer = analysis_result.get('analysis', '分析失败')
                query_data = {
                    "category": analysis_result.get('category'),
                    "detail": analysis_result.get('detail'),
                    "confidence": analysis_result.get('confidence')
                }
            elif intent_type == 'query_case':
                query_data = self._query_cases(intent_result)
                answer = self._generate_answer(question, intent_type, query_data)
            elif intent_type == 'count_stats':
                query_data = self._count_statistics(intent_result)
                answer = self._generate_answer(question, intent_type, query_data)
            elif intent_type == 'time_query':
                query_data = self._time_query(intent_result)
                answer = self._generate_answer(question, intent_type, query_data)
            else:
                # 一般闲聊
                answer = self._generate_answer(question, intent_type, None)
            
            return success_response(
                data={
                    "answer": answer,
                    "type": intent_type,
                    "sources": query_data if query_data else []
                },
                message="回答成功",
                code=status.HTTP_200_OK
            )
            
        except Exception as e:
            logger.error(f"[ERROR] 智能问答失败: {e}")
            return error_response(
                message="回答失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)}
            )
    
    def _analyze_intent(self, question: str) -> dict:
        """分析用户问题意图"""
        system_prompt = """你是一个专业的意图识别助手。请分析用户输入，判断其意图类型并提取关键信息。

支持的意图类型：
- query_case: 查询具体案例（包含姓名查询，如"张三有什么案例？"）
- count_stats: 统计数量（包含"多少"、"几个"等关键词）
- time_query: 时间相关查询（包含年份、月份）
- case_analysis: 案情分析（用户输入的是案情描述，需要AI分析违规类型）
- general: 一般闲聊或其他

判断规则：
- 如果输入是一段案情描述（包含违纪、违法、贪污、受贿等情节描述），type 必须是 case_analysis
- 如果输入是问句且包含人名，type 是 query_case
- 如果输入包含"多少"、"数量"、"统计"等词，type 是 count_stats
- 如果输入包含年份/月份，type 是 time_query

请返回 JSON 格式：
{
    "type": "意图类型",
    "name": "提取的姓名（如有）",
    "category": "提取的分类（如有：反贪/违纪/中央八大项）",
    "time": "提取的时间（如有）",
    "keywords": ["其他关键词"],
    "is_case_description": true/false  // 是否为案情描述
}

注意：
- 只返回纯 JSON，不要包含任何其他文本
- 如果输入超过50字且包含案情描述特征，判定为 case_analysis"""

        prompt_text = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ]
        
        result = OneChatDsR1(prompt_text=prompt_text, model="qwen-max").post()
        
        if "choices" not in result:
            # 简单启发式判断
            return self._simple_intent_detect(question)
        
        content = result["choices"][0]["message"]["content"]
        
        # 清理可能的代码块标记
        if "```json" in content:
            content = re.findall(r"```json\s*(.*?)\s*```", content, re.DOTALL)[0]
        elif "```" in content:
            content = re.findall(r"```\s*(.*?)\s*```", content, re.DOTALL)[0]
        
        try:
            result = json.loads(content)
            # 如果 AI 判断是案情描述，直接返回
            if result.get("is_case_description") or result.get("type") == "case_analysis":
                result["type"] = "case_analysis"
                result["case_text"] = question
            return result
        except json.JSONDecodeError:
            return self._simple_intent_detect(question)
    
    def _simple_intent_detect(self, text: str) -> dict:
        """简单的意图检测（备用）"""
        # 案情描述特征词
        case_keywords = ["违纪", "违法", "贪污", "受贿", "挪用", "公款", "违规", "失职", 
                        "渎职", "侵占", "腐败", "行贿", "私分", "虚报", "冒领", "截留"]
        
        # 统计关键词
        stat_keywords = ["多少", "几个", "数量", "统计", "总计", "共计", "共有"]
        
        # 如果文本较长且包含案情关键词，判定为案情分析
        if len(text) > 30 and any(kw in text for kw in case_keywords):
            return {"type": "case_analysis", "case_text": text}
        
        # 统计查询
        if any(kw in text for kw in stat_keywords):
            return {"type": "count_stats"}
        
        # 时间查询
        if re.search(r'\d{4}年?', text):
            return {"type": "time_query"}
        
        # 默认查询案例
        return {"type": "query_case", "name": text}
    
    def _query_cases(self, intent: dict) -> list:
        """查询案例"""
        name = intent.get('name', '')
        category = intent.get('category', '')
        
        qs = Information.objects.all()
        
        if name:
            qs = qs.filter(name__icontains=name)
        
        if category:
            qs = qs.filter(org_id__name__icontains=category)
        
        # 最多返回 10 条
        qs = qs.select_related('org_id')[:10]
        
        results = []
        for item in qs:
            results.append({
                "id": item.id,
                "name": item.name,
                "time": item.time.strftime('%Y-%m') if item.time else None,
                "text": item.text[:200] + "..." if len(item.text) > 200 else item.text,
                "category": item.org_id.name if item.org_id else "未分类"
            })
        
        return results
    
    def _count_statistics(self, intent: dict) -> dict:
        """统计数量"""
        category = intent.get('category', '')
        
        qs = Information.objects.all()
        
        if category:
            qs = qs.filter(org_id__name__icontains=category)
        
        # 总数量
        total = qs.count()
        
        # 按分类统计
        category_stats = (Information.objects
                         .filter(org_id__isnull=False)
                         .values('org_id__name')
                         .annotate(count=Count('id')))
        
        return {
            "total": total,
            "category_stats": list(category_stats)
        }
    
    def _time_query(self, intent: dict) -> list:
        """时间查询"""
        time_str = intent.get('time', '')
        
        qs = Information.objects.filter(time__isnull=False)
        
        # 提取年份
        year_match = re.search(r'(\d{4})', time_str)
        if year_match:
            year = year_match.group(1)
            qs = qs.filter(time__year=year)
        
        # 提取月份
        month_match = re.search(r'(\d{1,2})月', time_str)
        if month_match:
            month = int(month_match.group(1))
            qs = qs.filter(time__month=month)
        
        qs = qs.select_related('org_id')[:10]
        
        results = []
        for item in qs:
            results.append({
                "id": item.id,
                "name": item.name,
                "time": item.time.strftime('%Y-%m-%d') if item.time else None,
                "category": item.org_id.name if item.org_id else "未分类"
            })
        
        return results
    
    def _analyze_case(self, case_text: str) -> dict:
        """分析案情，判断违规类型"""
        system_prompt = """你是一名资深的纪检监察专家，精通中国共产党纪律处分条例、中华人民共和国监察法、中央八项规定及其实施细则。

请对提供的案情进行专业分析，判断其违反的纪律类型，并给出详细的分析理由。

## 分类体系

一级分类（必须选择其一）：
- 反贪
- 违纪
- 中央八大项

如果判定为"中央八大项"，需进一步选择二级分类：
- 改进调查研究
- 精简会议活动
- 精简文件简报
- 规范出访活动
- 改进警卫工作
- 改进新闻报道
- 严格文稿发表
- 厉行勤俭节约

## 分析要求

1. **一级分类判断**：给出明确的一级分类
2. **二级分类判断**：如果是中央八大项，给出具体的二级分类
3. **详细分析**：说明判断依据，引用相关条款或规定
4. **置信度**：给出置信度（高/中/低）

## 响应格式（必须严格遵循）

请返回 JSON 格式：
{
    "category": "一级分类（反贪/违纪/中央八大项）",
    "detail": "二级分类（如果是中央八大项，否则为空字符串）",
    "analysis": "详细的分析说明，包括判断依据和相关条款",
    "confidence": "高/中/低",
    "related_laws": ["相关的法律法规或条款"]
}

注意：
- 只返回纯 JSON，不要包含任何其他文本
- analysis 字段需要详细说明分析过程和依据
- 如果案情涉及多个违规类型，请分别列出"""

        prompt_text = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请分析以下案情：\n\n{case_text}"}
        ]
        
        result = OneChatDsR1(prompt_text=prompt_text, model="qwen3-next-80b-a3b-instruct").post()
        
        if "choices" not in result:
            return {
                "category": "无法判断",
                "detail": "",
                "analysis": "AI 服务调用失败，无法分析",
                "confidence": "低",
                "related_laws": []
            }
        
        content = result["choices"][0]["message"]["content"]
        
        # 清理可能的代码块标记
        if "```json" in content:
            match = re.findall(r"```json\s*(.*?)\s*```", content, re.DOTALL)
            if match:
                content = match[0]
        elif "```" in content:
            match = re.findall(r"```\s*(.*?)\s*```", content, re.DOTALL)
            if match:
                content = match[0]
        
        try:
            analysis = json.loads(content)
            return analysis
        except json.JSONDecodeError:
            # 如果解析失败，返回原始内容
            return {
                "category": "无法判断",
                "detail": "",
                "analysis": content,
                "confidence": "低",
                "related_laws": []
            }

    def _generate_answer(self, question: str, intent_type: str, query_data) -> str:
        """生成自然语言回答"""
        if intent_type == "general":
            # 一般闲聊，直接让 AI 回答
            prompt_text = [
                {"role": "system", "content": "你是一个专业的反腐倡廉智能助手，请以专业、友好的语气回答用户问题。"},
                {"role": "user", "content": question}
            ]
        else:
            # 基于查询数据生成回答
            system_prompt = """你是一个专业的反腐倡廉数据分析助手。请根据用户问题和查询结果，生成专业、准确的回答。

回答要求：
1. 直接回答用户问题，不要绕弯子
2. 如果查询到具体案例，简要概述案情
3. 如果是统计数据，说明数字含义
4. 保持专业、客观的语气"""

            context = f"用户问题：{question}\n\n查询结果：{json.dumps(query_data, ensure_ascii=False, indent=2)}"
            
            prompt_text = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": context}
            ]
        
        result = OneChatDsR1(prompt_text=prompt_text, model="qwen-max").post()
        
        if "choices" in result:
            return result["choices"][0]["message"]["content"]
        else:
            return "抱歉，我暂时无法回答这个问题。"
