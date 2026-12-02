"""The company graph stored in SQLite, used when NEO4J_FLAG is false.

It holds the same nodes and relationships that would otherwise be written to Neo4j: one row per node with its
properties (and embedding) as JSON, and one row per relationship.
"""

from tortoise import fields
from tortoise.models import Model


class GraphNode(Model):
    id = fields.CharField(max_length=128, primary_key=True)
    label = fields.CharField(max_length=32, db_index=True)
    properties = fields.JSONField(default=dict)
    embedding = fields.JSONField(null=True)

    class Meta:
        table = "graph_node"


class GraphRelationship(Model):
    id = fields.IntField(primary_key=True)
    rel_type = fields.CharField(max_length=32)
    source_id = fields.CharField(max_length=128, db_index=True)
    target_id = fields.CharField(max_length=128, db_index=True)

    class Meta:
        table = "graph_relationship"
        unique_together = (("rel_type", "source_id", "target_id"),)
