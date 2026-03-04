# serializers.py
from rest_framework import serializers
from .models import Org, Information

class InformationSerializer(serializers.ModelSerializer):
    org_name = serializers.CharField(source='org_id.name', read_only=True)
    class Meta:
        model = Information
        fields = "__all__"


class OrgSerializer(serializers.ModelSerializer):
    # 只展开一级子节点，避免深度爆炸
    informations = InformationSerializer(many=True, read_only=True)
    slug = serializers.SlugField(read_only=True)

    class Meta:
        model = Org
        fields = "__all__"


class MonthPieSerializer(serializers.Serializer):
    label = serializers.CharField()
    value = serializers.IntegerField()