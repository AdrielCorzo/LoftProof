"""Botón «Mostrar contraseña»: el script se carga en todas las páginas con campos de contraseña."""
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class PasswordToggleTests(TestCase):
    def test_script_is_loaded_where_there_are_passwords(self):
        for name in ("web:login", "web:signup"):
            with self.subTest(page=name):
                page = self.client.get(reverse(name))
                self.assertContains(page, "js/password.js")
                self.assertContains(page, 'type="password"')

    def test_script_and_styles_exist(self):
        script = finders.find("js/password.js")
        self.assertIsNotNone(script)
        with open(script, encoding="utf-8") as handle:
            code = handle.read()
        self.assertIn('button.type = "button"', code)  # el botón nunca envía el formulario
        self.assertIn("Show password", code)
        with open(finders.find("css/loftproof.css"), encoding="utf-8") as handle:
            self.assertIn(".pw-toggle", handle.read())
