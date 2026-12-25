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
from users.models import Profile


class ProfileSignalTest(TestCase):

    def test_profile_is_created_automatically_for_new_user(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        self.assertTrue(Profile.objects.filter(user=user).exists())

    def test_default_utype_is_academic(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        self.assertEqual(user.profile.utype, 'AC')

    def test_saving_existing_user_does_not_create_a_second_profile(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        user.first_name = 'John'
        user.save()
        self.assertEqual(Profile.objects.filter(user=user).count(), 1)

    def test_user_on_delete_cascade(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        user.delete()
        self.assertEqual(Profile.objects.count(), 0)
