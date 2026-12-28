from uuid import uuid4
from django.core.validators import MaxValueValidator
from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from cms.models import SitePage, PageSection
from dashboard.auth import admin_required
from dashboard.views import _base_context

PageForm = forms.modelform_factory(SitePage, fields=['title','seo_description','is_published'],
    labels={'seo_description':'Introduction'}, widgets={'seo_description':forms.Textarea(attrs={'rows':3})})


class HomeSection(forms.ModelForm):
    limit = forms.IntegerField(min_value=1, max_value=24, label='Items shown')

    class Meta:
        model = PageSection
        fields = ['heading','body','cta_label','limit','sort_order','is_visible']
        labels = {'body':'Description', 'cta_label':'Button text', 'sort_order':'Display order'}
        widgets = {'body':forms.Textarea(attrs={'rows':2})}

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        key = self.instance.key
        self.fields['heading'].required = True
        self.fields['limit'].initial = (self.instance.extra or {}).get('limit', 6)
        if key in ('clubs','cities','countries'):
            self.fields.pop('cta_label')
        else:
            self.fields['cta_label'].required = True
        if key == 'clubs':
            self.fields.pop('body')
        if key == 'seller':
            self.fields.pop('limit')
        elif key in ('cities','venues','countries','spotlight','fixtures'):
            self.fields['limit'].validators.append(MaxValueValidator(12))
            self.fields['limit'].widget.attrs['max'] = 12

    def save(self,commit=True):
        self.instance.extra = {**(self.instance.extra or {}),'limit':self.cleaned_data.get('limit',1)}
        return super().save(commit=commit)


@admin_required
def editor(request):
    pages = SitePage.objects.filter(slug__startswith='epl-', page_type=SitePage.TYPE_CONTENT).order_by('slug')
    slug = request.GET.get('page','epl-ar-about-us')
    page = get_object_or_404(pages,slug=slug)
    labels = '-labels-' in slug
    footer = slug.endswith('-footer') or labels
    fields = ['heading','body'] if footer else ['heading','body','sort_order','is_visible']
    Sections = forms.inlineformset_factory(SitePage,PageSection,fields=fields,
        widgets={'body':forms.Textarea(attrs={'rows':4})},extra=0 if footer else 1,can_delete=False)
    if slug.endswith('-homepage'):
        Sections = forms.inlineformset_factory(SitePage,PageSection,form=HomeSection,extra=0,can_delete=False)
    data = request.POST if request.method=='POST' else None
    form = PageForm(data,instance=page)
    sections = Sections(data,instance=page)
    if labels:
        for row in sections:
            row.fields['heading'].disabled = True
            row.fields['body'].widget.attrs['rows'] = 2
    if data is not None and form.is_valid() and sections.is_valid():
        with transaction.atomic():
            form.save()
            for section in sections.save(commit=False):
                if not section.key:
                    section.key = 'part-' + uuid4().hex[:12]
                section.save()
        messages.success(request,'EPL World content saved.')
        return redirect(request.get_full_path())
    return render(request,'dashboard/epl_pages.html',_base_context(request,title='EPL World pages',
        active='epl-pages',pages=pages,editing=page,form=form,sections=sections,rtl=slug.startswith('epl-ar-')))
