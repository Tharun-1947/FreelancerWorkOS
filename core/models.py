from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    currency = models.CharField(max_length=10, default='INR')
    plan = models.CharField(max_length=20, default='free')
    created_at = models.DateTimeField(auto_now_add=True)

class Client(models.Model):
    STATUS_CHOICES = [('active','Active'),('inactive','Inactive')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='clients')
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    company = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name
    def total_earned(self): return self.invoices.filter(status='paid').aggregate(total=models.Sum('total'))['total'] or 0
    def project_count(self): return self.projects.count()
    class Meta: ordering = ['-created_at']

class Project(models.Model):
    STATUS_CHOICES = [('active','Active'),('completed','Completed'),('paused','Paused'),('cancelled','Cancelled')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='projects')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    estimated_hours = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name
    def logged_hours(self): return self.time_entries.aggregate(total=models.Sum('hours'))['total'] or 0
    def progress_pct(self):
        if self.estimated_hours and float(self.estimated_hours) > 0:
            return min(100, int((float(self.logged_hours()) / float(self.estimated_hours)) * 100))
        return 0
    def milestone_done_count(self):
        return self.milestones.filter(completed=True).count()
    class Meta: ordering = ['-created_at']

class Milestone(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=False)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Task(models.Model):
    STATUS_CHOICES = [('pending','Pending'),('in_progress','In Progress'),('done','Done')]
    PRIORITY_CHOICES = [('low','Low'),('medium','Medium'),('high','High')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tasks')
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    client = models.ForeignKey(Client, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks')
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ['-created_at']

class TimeEntry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='time_entries')
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='time_entries')
    task = models.ForeignKey(Task, on_delete=models.SET_NULL, null=True, blank=True, related_name='time_entries')
    description = models.CharField(max_length=300, blank=True)
    hours = models.DecimalField(max_digits=6, decimal_places=2)
    date = models.DateField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ['-date','-created_at']

class Invoice(models.Model):
    STATUS_CHOICES = [('draft','Draft'),('sent','Sent'),('paid','Paid'),('overdue','Overdue')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='invoices')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='invoices')
    invoice_number = models.CharField(max_length=50)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def save(self, *args, **kwargs):
        if not self.invoice_number:
            count = Invoice.objects.filter(user=self.user).count()
            self.invoice_number = f"INV-{str(count+1).zfill(4)}"
        super().save(*args, **kwargs)
    class Meta: ordering = ['-created_at']

class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    description = models.CharField(max_length=300)
    quantity = models.DecimalField(max_digits=8, decimal_places=2, default=1)
    rate = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    def save(self, *args, **kwargs):
        self.amount = self.quantity * self.rate
        super().save(*args, **kwargs)


class Workpad(models.Model):
    """Professional note-taking and scheduling tool for freelancers"""
    TYPE_CHOICES = [('note','Note'),('plan','Project Plan'),('meeting','Meeting Log'),('idea','Idea'),('checklist','Checklist')]
    PRIORITY_CHOICES = [('low','Low'),('medium','Medium'),('high','High')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='workpad_entries')
    project = models.ForeignKey('Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='workpad_entries')
    client = models.ForeignKey('Client', on_delete=models.SET_NULL, null=True, blank=True, related_name='workpad_entries')
    title = models.CharField(max_length=300)
    content = models.TextField(blank=True)
    entry_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='note')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    tags = models.CharField(max_length=300, blank=True, help_text='Comma-separated tags')
    is_pinned = models.BooleanField(default=False)
    scheduled_date = models.DateField(null=True, blank=True)
    is_done = models.BooleanField(default=False)
    color = models.CharField(max_length=20, default='green')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def tag_list(self):
        return [t.strip() for t in self.tags.split(',') if t.strip()] if self.tags else []

    class Meta:
        ordering = ['-is_pinned', '-updated_at']
