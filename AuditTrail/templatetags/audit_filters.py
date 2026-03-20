from django import template

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """
    Template filter per accedere agli elementi di un dizionario.
    Uso: {{ my_dict|get_item:key }}
    """
    if dictionary is None:
        return ''
    return dictionary.get(key, '')
