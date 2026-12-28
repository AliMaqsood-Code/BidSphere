from django import forms


class LogoForm(forms.Form):
    logo = forms.ImageField()

    def clean_logo(self):
        logo = self.cleaned_data["logo"]
        if logo.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Logo must be 2 MB or smaller.")
        return logo