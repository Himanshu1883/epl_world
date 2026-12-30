import re
from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from cms.interface_copy import inventory, identity, overrides, KIND
from cms.models import LocaleString
from dashboard.auth import admin_required
from dashboard.views import _base_context


@admin_required
@require_http_methods(['GET','POST'])
def interface_editor(request):
    registry = inventory()
    saved = overrides()
    query = request.GET.get('q','').strip()[:160]
    group = request.GET.get('group','')
    if not query and group not in registry:
        group = 'ticket-options'
    groups = [(key,key.replace('-', ' ').capitalize(),len(rows)) for key,rows in sorted(registry.items())]
    rows = []
    submitted = {}
    errors = []
    for key, title, _ in groups:
        if not query and group != key:
            continue
        seen = set()
        for pair in registry[key]:
            fields = []
            for lang in ('en','ar'):
                source = pair[lang]
                value = saved.get(key,{}).get(source,source)
                name = key + '_' + identity(lang,source)
                fields.append(dict(name=name,lang=lang,source=source,value=value,edited=value!=source))
            if query and query.casefold() not in ' '.join(f['source']+' '+f['value'] for f in fields).casefold():
                continue
            for field in fields:
                name = field['name']
                if name in seen:
                    field['shared'] = True
                    continue
                seen.add(name)
                if request.method=='POST' and name in request.POST:
                    text=request.POST[name].strip()
                    source=field['source']
                    if not text:
                        text=source
                    if source.endswith(' ') and not text.endswith(' '):
                        text+=' '
                    if source.startswith(' ') and not text.startswith(' '):
                        text=' '+text
                    tokens = r'\{[a-z]+\}|%s'
                    if sorted(re.findall(tokens,text))!=sorted(re.findall(tokens,source)):
                        errors.append(f'Keep the original placeholders in “{source}”.')
                    if len(text)>2000:
                        errors.append('Keep each label under 2,001 characters.')
                    if text!=field['value']:
                        submitted[name]=(key,field['lang'],source,text)
                    field['value']=text
            rows.append(dict(title=title,fields=fields))
    if request.method=='POST' and not errors:
        with transaction.atomic():
            for key,lang,source,value in submitted.values():
                lookup=dict(object_type=KIND,object_id=key,locale=lang,field_name=identity(lang,source))
                if value==source:
                    LocaleString.objects.filter(**lookup).delete()
                else:
                    LocaleString.objects.update_or_create(**lookup,defaults={'value':value})
        messages.success(request, f'Saved {len(submitted)} changes. Refresh the storefront after 15 seconds.')
        return redirect(request.get_full_path())
    return render(request,'dashboard/interface_copy.html',_base_context(request,active='interface-copy',
        title='Storefront labels',groups=groups,group=group,rows=rows,query=query,errors=errors))
