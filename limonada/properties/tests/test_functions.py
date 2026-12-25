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
import os
import shutil
import tempfile

# Django
from django.test import SimpleTestCase, TestCase, override_settings

# local Django
from properties.functions import bokeh_data, get_float, properties_types


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')


class GetFloatTest(SimpleTestCase):

    def test_valid_float_string(self):
        self.assertEqual(get_float('3.14'), (True, 3.14))

    def test_non_numeric_string(self):
        self.assertEqual(get_float('abc'), (False, 'abc'))


class PropertiesTypesTest(SimpleTestCase):

    def test_returns_slug_per_prop_code(self):
        types = properties_types()
        self.assertEqual(types['APL'], 'Area_per_lipid')
        self.assertEqual(types['THK'], 'Thickness')
        self.assertEqual(types['ORD'], 'Order_parameter')


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class BokehDataTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def _write(self, name, content):
        path = os.path.join(MEDIA_ROOT, name)
        with open(path, 'w') as f:
            f.write(content)
        return name

    def test_xy_data_is_plotted(self):
        content = (
            '@TYPE xy\n'
            '@ title "Area per lipid"\n'
            '@ xaxis label "Time (ns)"\n'
            '@ yaxis label "Area (nm^2)"\n'
            '0.0 0.65\n'
            '1.0 0.66\n'
            '2.0 0.64\n'
        )
        filename = self._write('apl.xvg', content)
        test, script, div = bokeh_data(filename)
        self.assertTrue(test)
        self.assertIn('Area per lipid', script)

    def test_empty_data_is_reported(self):
        filename = self._write('empty.xvg', '# just a comment\n')
        test, script, div = bokeh_data(filename)
        self.assertFalse(test)

    def test_single_row_data_is_plotted_as_histogram(self):
        content = (
            '@TYPE xy\n'
            '@ s0 legend "Upper leaflet"\n'
            '@ s1 legend "Lower leaflet"\n'
            '0.0 0.65 0.63\n'
        )
        filename = self._write('single.xvg', content)
        test, script, div = bokeh_data(filename)
        self.assertTrue(test)
        self.assertIn('Upper leaflet', script)
