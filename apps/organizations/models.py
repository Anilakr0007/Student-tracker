from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Organization(models.Model):
    """A tenant. Every user, course, and enrollment belongs to exactly one
    organization; nothing is shared across organizations except the
    platform-level Django admin (superusers only).
    """

    name = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(unique=True, max_length=220, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("organizations:login", args=[self.slug])
