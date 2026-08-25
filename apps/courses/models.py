from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Course(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    organization = models.ForeignKey(
        "organizations.Organization", related_name="courses", on_delete=models.CASCADE
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, max_length=220, blank=True)
    description = models.TextField(blank=True)
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="courses_taught",
        on_delete=models.PROTECT,
        limit_choices_to={"role__in": ["instructor", "admin"]},
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    # 0 = free (the default — most of the app assumes free enrollment).
    # Paid courses route through apps.billing's Stripe Checkout instead of
    # the plain enroll() view.
    price_cents = models.PositiveIntegerField(default=0)
    currency = models.CharField(max_length=3, default="usd")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    @property
    def is_paid(self):
        return self.price_cents > 0

    @property
    def price_display(self):
        if not self.is_paid:
            return "Free"
        return f"${self.price_cents / 100:,.2f} {self.currency.upper()}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)
            # Slugs are global (URLs aren't org-prefixed yet), so namespace
            # by org to keep two tenants from colliding on "onboarding".
            self.slug = f"{self.organization.slug}-{base}" if self.organization_id else base
        if not self.instructor.organization_id == self.organization_id:
            raise ValueError("Course instructor must belong to the same organization as the course.")
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("courses:detail", args=[self.slug])

    @property
    def total_lessons(self):
        return Lesson.objects.filter(section__course=self).count()


class Section(models.Model):
    course = models.ForeignKey(Course, related_name="sections", on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.course.title} — {self.title}"


class Lesson(models.Model):
    class ContentType(models.TextChoices):
        VIDEO = "video", "Video"
        DOCUMENT = "document", "Document"
        TEXT = "text", "Text"
        QUIZ = "quiz", "Quiz"

    section = models.ForeignKey(Section, related_name="lessons", on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    content_type = models.CharField(max_length=20, choices=ContentType.choices)
    video_file = models.FileField(upload_to="lessons/video/", blank=True, null=True)
    document_file = models.FileField(upload_to="lessons/document/", blank=True, null=True)
    text_content = models.TextField(blank=True, help_text="Used when content type is Text")
    duration_seconds = models.PositiveIntegerField(
        blank=True, null=True, help_text="Video duration in seconds — required for accurate watch-progress tracking"
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    @property
    def course(self):
        return self.section.course


class Quiz(models.Model):
    lesson = models.OneToOneField(Lesson, related_name="quiz", on_delete=models.CASCADE)
    passing_score_pct = models.PositiveIntegerField(default=70)

    def __str__(self):
        return f"Quiz: {self.lesson.title}"


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, related_name="questions", on_delete=models.CASCADE)
    text = models.CharField(max_length=500)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


class Choice(models.Model):
    question = models.ForeignKey(Question, related_name="choices", on_delete=models.CASCADE)
    text = models.CharField(max_length=300)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.text
