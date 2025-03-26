import os
from openai import OpenAI
from django.http import JsonResponse
from django.shortcuts import render
from django.apps import apps
from django.db import connection

# Configura la tua API di OpenAI con una variabile d'ambiente
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Controllo gruppi utenti
def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

# View principale
def vwIA(request):
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'IA'
    }
    return render(request, 'IA/tplIA.html', context)

# Ottenere la struttura dei modelli Django
def get_model_structure():
    model_info = {}
    for model in apps.get_models():
        model_name = model._meta.db_table
        fields = {field.name: field.get_internal_type() for field in model._meta.fields}
        model_info[model_name] = fields
    return model_info

# Generare il prompt per l'IA
def generate_prompt(user_input):
    model_structure = get_model_structure()
    prompt = f"""
    Database schema:
    {model_structure}

    User request:
    {user_input}

    Generate an optimized and safe SQL query based on the above schema.
    """
    return prompt

# Generare la query SQL con OpenAI
def generate_sql_query(user_input):
    prompt = generate_prompt(user_input)
    try:
        # Usa il nuovo metodo per fare la richiesta
        response = client.completions.create(
            #model="gpt-4o",  # Specifica il modello corretto
            model='gpt-3.5-turbo',
            prompt=prompt,
            max_tokens=2000,  # Imposta un limite per i token della risposta
            temperature=0.5,  # Controlla la creatività della risposta
        )
        sql_query = response.choices[0].text.strip()

        # Verifica se la query è valida
        if not sql_query.lower().startswith("select") and not sql_query.lower().startswith("insert") and not sql_query.lower().startswith("update") and not sql_query.lower().startswith("delete"):
            raise ValueError("La query generata non è una query SQL valida.")
        
        return sql_query
    except Exception as e:
        # Gestione degli errori: restituisci un messaggio di errore chiaro
        return f"Errore nella generazione della query: {str(e)}"


# Eseguire la query SQL sul database Django
def execute_sql(query):
    try:
        with connection.cursor() as cursor:
            cursor.execute(query)
            results = cursor.fetchall()
        return results
    except Exception as e:
        return str(e)

# View per l'analisi dati
def vwAnalyzeData(request):
    question = request.GET.get('query', '').lower()

    # Chiamata alla funzione per generare la query SQL
    sql_query = generate_sql_query(question)

    # Verifica se la query è valida
    if sql_query.startswith("Errore"):
        return JsonResponse({'error': sql_query}, status=400)

    # Eseguiamo la query SQL sul database
    try:
        # Eseguiamo la query sul database
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute(sql_query)
            result = cursor.fetchall()

        # Se la query ha successo, restituiamo i dati
        return JsonResponse({'result': result, 'query': sql_query})

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)
