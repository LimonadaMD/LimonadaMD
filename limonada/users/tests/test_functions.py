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

# Django
from django.contrib.auth.models import User
from django.test import TestCase

# local Django
from users.functions import account_activation_token


class AccountActivationTokenTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def test_token_is_valid_for_the_user_it_was_made_for(self):
        token = account_activation_token.make_token(self.user)
        self.assertTrue(account_activation_token.check_token(self.user, token))

    def test_token_is_invalidated_once_user_is_activated(self):
        'is_active is part of the hash, so a token minted while inactive stops validating once activated.'
        self.user.is_active = False
        self.user.save()
        token = account_activation_token.make_token(self.user)
        self.user.is_active = True
        self.user.save()
        self.assertFalse(account_activation_token.check_token(self.user, token))

    def test_token_is_rejected_for_a_different_user(self):
        other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        token = account_activation_token.make_token(self.user)
        self.assertFalse(account_activation_token.check_token(other, token))

    def test_garbage_token_is_rejected(self):
        self.assertFalse(account_activation_token.check_token(self.user, 'not-a-real-token'))
