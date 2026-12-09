import math

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import CharField, Count, IntegerField, OuterRef, Subquery
from django.db.models.functions import Cast, Coalesce


class CrimeQuerySet(models.QuerySet):
    def with_comment_count(self):
        """Annotate each report with its public comment count in a single query.

        Matches what {% get_comment_count %} counted per row, without the
        per-report queries that made the 2009 home page run 402 queries.
        """
        from django_comments.models import Comment

        counts = (
            Comment.objects.filter(
                content_type=ContentType.objects.get_for_model(self.model),
                object_pk=Cast(OuterRef('pk'), CharField()),
                site_id=settings.SITE_ID,
                is_public=True,
                is_removed=False,
            )
            .order_by()
            .values('object_pk')
            .annotate(total=Count('pk'))
            .values('total')
        )
        return self.annotate(
            comment_count=Coalesce(Subquery(counts, output_field=IntegerField()), 0)
        )


class Crime(models.Model):
    """Crime report submitted by a member of the public."""

    headline = models.CharField(max_length=100)
    date = models.DateField()
    location = models.CharField(max_length=300)
    lat = models.FloatField()
    lng = models.FloatField()
    zoom = models.IntegerField()
    details = models.TextField()
    author = models.CharField(max_length=50)
    password = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CrimeQuerySet.as_manager()

    def __str__(self) -> str:
        return self.headline

    def map_point(self):
        """Map position for the Leaflet scripts, or None if it cannot be drawn.

        Rendered with json_script. Python's json writes inf and nan as
        Infinity and NaN, which JSON.parse rejects, so such rows are skipped
        rather than breaking every map on the page.
        """
        if not all(math.isfinite(v) for v in (self.lat, self.lng)):
            return None
        return {'lat': self.lat, 'lng': self.lng, 'zoom': self.zoom}
