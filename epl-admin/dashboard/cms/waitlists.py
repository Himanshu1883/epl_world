from django import forms
from django.contrib import messages
from django.forms import formset_factory
from django.shortcuts import get_object_or_404, redirect, render

from dashboard.auth import admin_required
from dashboard.views import _base_context
from storefront.models import WaitlistContent
from storefront.seo_inventory import PUBLIC


class WaitlistForm(forms.ModelForm):
    class Meta:
        model = WaitlistContent
        fields = ('path', 'introduction', 'published')
        widgets = {
            'path': forms.TextInput(attrs={'placeholder': '/en/italy-tickets'}),
            'introduction': forms.Textarea(attrs={'rows': 5, 'dir': 'auto'}),
        }

    def clean_path(self):
        path = self.cleaned_data['path'].lower().rstrip('/')
        if not PUBLIC.fullmatch(path):
            raise forms.ValidationError('Enter a storefront path beginning with /en/ or /ar/.')
        return path


class Question(forms.Form):
    question = forms.CharField(max_length=300, widget=forms.TextInput(attrs={'dir': 'auto'}))
    answer = forms.CharField(widget=forms.Textarea(attrs={'rows': 3, 'dir': 'auto'}))


Questions = formset_factory(Question, extra=1, can_delete=True, max_num=30, validate_max=True)


@admin_required
def waitlists(request, pk=None):
    instance = get_object_or_404(WaitlistContent, pk=pk) if pk else None
    data = request.POST if request.method == 'POST' else None
    form = WaitlistForm(data, instance=instance)
    questions = Questions(data, initial=instance.faqs if instance else [])
    if data is not None and form.is_valid() and questions.is_valid():
        item = form.save(commit=False)
        item.faqs = [dict(question=q['question'], answer=q['answer'])
                     for q in questions.cleaned_data if q and not q.get('DELETE')]
        item.save()
        messages.success(request, 'Waitlist content saved.')
        return redirect('dashboard:waitlist-edit', pk=item.pk)
    search = request.GET.get('q', '').strip()
    pages = WaitlistContent.objects.filter(path__icontains=search).order_by('-updated_at')[:50]
    return render(request, 'dashboard/cms/waitlists.html', _base_context(
        request, title='Waitlist pages', active='waitlists', workspace=True,
        form=form, questions=questions, pages=pages, search=search))
