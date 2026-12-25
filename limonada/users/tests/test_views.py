# -*- coding: utf-8; Mode: python; tab-width: 4; indent-tabs-mode:nil; -*-
# vim: tabstop=4 expandtab shiftwidth=4 softtabstop=4
#
#    Limonada is accessible at https://limonada.univ-reims.fr/
#    Copyright (C) 2016-2020 - The Limonada Team (see the AUTHORS file)
#
#    This file is part of Limonada.
#
#    Limonada is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    Limonada is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with Limonada.  If not, see <http://www.gnu.org/licenses/>.

# standard library
import simplejson

# Django
from django.contrib.auth.models import User
from django.core import mail
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

# local Django
from users.context_processors import include_login_form
from users.forms import LoginForm
from users.functions import account_activation_token


class SignupViewTest(TestCase):

    def test_get_renders_empty_form(self):
        response = self.client.get(reverse('signup'))
        self.assertEqual(response.status_code, 200)

    def test_valid_signup_creates_inactive_user_and_sends_activation_email(self):
        data = {
            'username': 'john', 'first_name': 'John', 'last_name': 'Lennon', 'email': 'lennon@thebeatles.com',
            'password1': 'a-very-unlikely-pw123', 'password2': 'a-very-unlikely-pw123', 'utype': 'AC',
            'institution': 'Univ. Reims', 'position': 'Researcher', 'address': '', 'miscellaneous': '',
        }
        response = self.client.post(reverse('signup'), data)
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username='john')
        self.assertFalse(user.is_active)
        self.assertEqual(user.profile.institution, 'Univ. Reims')
        # review_notification() sends a separate admin-facing email in addition to the activation email
        self.assertEqual(len(mail.outbox), 2)
        self.assertTrue(any('lennon@thebeatles.com' in m.to for m in mail.outbox))


class ActivationViewTest(TestCase):

    def setUp(self):
        self.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        self.user.is_active = False
        self.user.save()
        self.uidb64 = urlsafe_base64_encode(force_bytes(self.user.pk))

    def test_valid_token_activates_and_logs_in(self):
        token = account_activation_token.make_token(self.user)
        response = self.client.get(reverse('activation', args=[self.uidb64, token]))
        self.assertRedirects(response, reverse('homepage'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_invalid_token_renders_invalid_page(self):
        response = self.client.get(reverse('activation', args=[self.uidb64, 'bogus-token']))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'users/activation_invalid.html')
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)


class UpdateViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.user.profile.institution = 'Univ. Reims'
        cls.user.profile.position = 'Researcher'
        cls.user.profile.save()

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('update'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_get_prefills_form_from_profile(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('update'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['form'].initial['institution'], 'Univ. Reims')

    def test_post_updates_user_and_profile(self):
        self.client.login(username='john', password='johnpassword')
        data = {
            'first_name': 'John', 'last_name': 'Lennon', 'email': 'lennon@thebeatles.com', 'utype': 'CO',
            'institution': 'New Institution', 'position': 'Lead Researcher', 'address': '', 'miscellaneous': '',
        }
        response = self.client.post(reverse('update'), data)
        self.assertRedirects(response, reverse('homepage'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.profile.institution, 'New Institution')
        self.assertEqual(self.user.profile.utype, 'CO')


class UserInfoViewTest(TestCase):

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('userinfo'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_authenticated_user_can_view(self):
        User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('userinfo'))
        self.assertEqual(response.status_code, 200)


class UserDetailViewTest(TestCase):

    def test_detail_renders(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        response = self.client.get(reverse('userdetail', args=[user.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['homepage'])


class UserAutocompleteViewTest(TestCase):

    def test_filters_by_username(self):
        User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        response = self.client.get(reverse('user-autocomplete'), {'q': 'john'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class IncludeLoginFormContextProcessorTest(TestCase):

    def test_returns_a_login_form(self):
        request = RequestFactory().get('/')
        context = include_login_form(request)
        self.assertIsInstance(context['login_form'], LoginForm)
