from django.db import models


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

    def __str__(self) -> str:
        return self.headline
