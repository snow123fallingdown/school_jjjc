from django.db import models

from organizations.abstract import (
    AbstractOrganization,
)


class Org(AbstractOrganization):
    """

    """

    ORG_TYPES = (
        ("organization", "组织"),
        ("sub_organization", "子组织"),
        ("regulation", "细则")

    )
    org_type = models.CharField(max_length=200, choices=ORG_TYPES)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE
    )
    name = models.CharField(max_length=128, blank=True, null=True)
    description = models.TextField(blank=True, null=True)

    def get_descendants(self):
        """获取所有后代节点"""
        descendants = []
        for child in self.children.all():
            descendants.append(child)
            descendants.extend(child.get_descendants())
        return descendants

    def get_ancestors(self):
        """获取所有祖先节点"""
        ancestors = []
        if self.parent:
            ancestors.append(self.parent)
            ancestors.extend(self.parent.get_ancestors())
        return ancestors
    

class Information(models.Model):
    name = models.CharField(max_length=128, blank=True, null=True)
    time = models.DateField(blank=True, null=True)
    text = models.TextField(max_length=30000, blank=True, null=True)
    org_id = models.ForeignKey(Org, on_delete=models.CASCADE, related_name="informations")