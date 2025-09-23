from django import forms

class PersonnelForm(forms.Form):
    nom = forms.CharField(label="Nom", max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    societe = forms.ChoiceField(label="Société", choices=[], widget=forms.Select(attrs={"class": "form-control"}))
    poste = forms.CharField(label="Poste", max_length=100, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(label="Email", required=False, widget=forms.EmailInput(attrs={"class": "form-control"}))
    telephone = forms.CharField(label="Téléphone", max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))

    def __init__(self, *args, **kwargs):
        societes_choices = kwargs.pop('societes_choices', [])
        super().__init__(*args, **kwargs)
        self.fields['societe'].choices = societes_choices
