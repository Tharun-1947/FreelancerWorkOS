from django import template
register = template.Library()

@register.filter
def split(value, arg):
    return value.split(arg)

@register.filter  
def replace(value, arg):
    old, new = arg.split(",", 1)
    return value.replace(old, new)

@register.filter
def get_item(lst, index):
    try:
        return lst[int(index)]
    except (IndexError, TypeError):
        return ''
