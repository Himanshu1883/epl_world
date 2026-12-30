from uuid import uuid4
from hashlib import sha256
import re
from django.urls import reverse
from django.core.validators import MaxValueValidator
from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from cms.models import SitePage, PageSection
from dashboard.auth import admin_required
from dashboard.views import _base_context

class PageForm(forms.ModelForm):
    alias = forms.RegexField(r'^[a-z0-9]+(?:-[a-z0-9]+)*$', required=False, max_length=80,
        label='Custom URL slug', help_text='Optional alternate address under /en/p/ or /ar/p/. The original address still works.')
    action = forms.CharField(required=False, max_length=80, label='Button text')
    link = forms.CharField(required=False, max_length=512, label='Button URL',
        help_text='Use /advance-search for a local page or a full HTTPS address.')

    class Meta:
        model = SitePage
        fields = ['title','seo_description','seo_image_url','alias','action','link','is_published']
        labels = {'seo_description':'Introduction','seo_image_url':'Image URL'}
        widgets = {'seo_description':forms.Textarea(attrs={'rows':3})}

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.initial.update({k:self.instance.extra.get(k,'') for k in ('alias','action','link')})
        key=self.instance.slug[7:]
        if key.startswith('labels-') or key=='footer':
            for name in ('alias','action','link','seo_image_url'):
                self.fields.pop(name)
        elif key.startswith('guide-'):
            for name in ('alias','action','link'):
                self.fields.pop(name)

    def clean_alias(self):
        value=self.cleaned_data['alias']
        if value and SitePage.objects.filter(slug__startswith=self.instance.slug[:7],extra__alias=value).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This address is already in use.')
        return value

    def clean_link(self):
        from django.utils.http import url_has_allowed_host_and_scheme
        from urllib.parse import urlsplit
        value=self.cleaned_data['link']
        if value:
            if value.startswith('/'):
                if not url_has_allowed_host_and_scheme(value, allowed_hosts=set()) or value.startswith('//'):
                    raise forms.ValidationError('Enter a local path.')
            else:
                forms.URLField(assume_scheme='https').clean(value)
                if urlsplit(value).scheme!='https':
                    raise forms.ValidationError('Use an HTTPS link.')
        return value

    def clean(self):
        data=super().clean()
        if bool(data.get('action'))!=bool(data.get('link')):
            raise forms.ValidationError('Enter both the button text and URL.')
        return data

    def save(self,commit=True):
        self.instance.extra={**self.instance.extra,**{k:self.cleaned_data[k] for k in ('alias','action','link') if k in self.fields}}
        return super().save(commit=commit)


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
    if request.method == 'POST' and request.POST.get('open_target'):
        path = request.POST.get('target','').strip()
        match = re.fullmatch(r'/(en|ar)/([a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*)/?', path)
        if not match or len(path)>255 or match[2].startswith('p/'):
            messages.error(request,'Use a storefront path such as /en/blog/article-slug, without query parameters.')
            return redirect(request.get_full_path())
        target = match[2]
        suffix = 'overlay-' + sha256(target.encode()).hexdigest()[:24]
        with transaction.atomic():
            for language in ('ar','en'):
                SitePage.objects.get_or_create(slug=f'epl-{language}-{suffix}',defaults={
                    'title':target,'extra':{'target':target},'page_type':SitePage.TYPE_CONTENT,'is_published':False})
        return redirect(reverse('dashboard:epl-pages')+'?page=epl-'+match[1]+'-'+suffix)
    labels = '-labels-' in slug
    footer = slug.endswith('-footer') or labels
    fields = ['heading','body'] if footer else ['heading','body','sort_order','is_visible']
    if slug.endswith('-about-us'):
        fields += ['background_image_url']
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
        active='epl-pages',language=slug[4:6],key=slug[7:],
        counterpart=slug[:4]+('en' if slug.startswith('epl-ar-') else 'ar')+slug[6:],
        pages=pages,editing=page,form=form,sections=sections,rtl=slug.startswith('epl-ar-')))
