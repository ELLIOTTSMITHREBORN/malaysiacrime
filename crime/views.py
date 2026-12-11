from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CrimeCreateForm, CrimeUpdateForm
from .models import Crime

READ_METHODS = ('GET', 'HEAD')


def show(request, id, template_name='crime/show.html'):
    """Show a reported crime."""
    if request.method not in READ_METHODS:
        return HttpResponseRedirect(request.path)
    crime = get_object_or_404(Crime, pk=id)
    return render(request, template_name, {'crime': crime})


def create(request, template_name='crime/create.html'):
    """Report a crime."""
    if request.method == 'POST':
        form = CrimeCreateForm(request.POST)
        if form.is_valid():
            crime = form.save()
            return redirect('crime-show', id=crime.pk)
    elif request.method in READ_METHODS:
        form = CrimeCreateForm()
    else:
        return HttpResponseRedirect(request.path)

    return render(request, template_name, {'form': form})


def update(request, id, template_name='crime/update.html'):
    """Update an existing crime report."""
    crime = get_object_or_404(Crime, pk=id)

    if request.method == 'POST':
        # Bind the form to a separate instance: ModelForm validation copies the
        # submitted values onto its instance, while the template keeps showing
        # the stored location after a failed update (2009 behaviour).
        form = CrimeUpdateForm(request.POST, instance=Crime.objects.get(pk=crime.pk))
        if form.is_valid():
            crime = form.save()
            return redirect('crime-show', id=crime.pk)
    elif request.method in READ_METHODS:
        form = CrimeUpdateForm(instance=crime)
    else:
        return HttpResponseRedirect(request.path)

    return render(request, template_name, {'crime': crime, 'form': form})
