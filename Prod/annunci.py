import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from Plan.models import Annunci
from .forms import AnnuncioForm
from .views import isGeko


@user_passes_test(isGeko)
@login_required
def vwListaAnnunci(request):
    annunci = Annunci.objects.all().order_by('-date', '-id')
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Annunci',
        'annunci': annunci,
    }
    return render(request, 'Annunci/tplListaAnnunci.html', context)


@user_passes_test(isGeko)
@login_required
def vwCreaAnnuncio(request):
    if request.method == 'POST':
        form = AnnuncioForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('ListaAnnunci')
    else:
        form = AnnuncioForm(initial={'date': datetime.date.today(), 'active': True})

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Nuovo Annuncio',
        'form': form,
    }
    return render(request, 'Annunci/tplFormAnnuncio.html', context)


@user_passes_test(isGeko)
@login_required
def vwModificaAnnuncio(request, annuncio_id):
    annuncio = get_object_or_404(Annunci, pk=annuncio_id)
    if request.method == 'POST':
        form = AnnuncioForm(request.POST, instance=annuncio)
        if form.is_valid():
            form.save()
            return redirect('ListaAnnunci')
    else:
        form = AnnuncioForm(instance=annuncio)

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Modifica Annuncio',
        'form': form,
        'annuncio': annuncio,
    }
    return render(request, 'Annunci/tplFormAnnuncio.html', context)


@user_passes_test(isGeko)
@login_required
def vwToggleAnnuncio(request, annuncio_id):
    annuncio = get_object_or_404(Annunci, pk=annuncio_id)
    annuncio.active = not annuncio.active
    annuncio.save()
    return redirect('ListaAnnunci')
