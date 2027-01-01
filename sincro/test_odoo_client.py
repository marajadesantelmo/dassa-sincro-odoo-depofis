# -*- coding: utf-8 -*-
"""Tests de la guarda de escritura de Odoo y del límite de espera.

    python -m unittest sincro.test_odoo_client -v

No tocan la red: cada caso tiene que levantar PermissionError ANTES de
conectar. Si alguno llegara a conectarse, es que la guarda se rompió.
"""

import collections
import contextlib
import socket
import time
import unittest
import xmlrpc.client
from unittest import mock

import sincronizar
from sincro import odoo_client as odoo


class TestGuardaEscritura(unittest.TestCase):

    def setUp(self):
        odoo._escritura_habilitada = False

    def tearDown(self):
        odoo._escritura_habilitada = False

    def test_sin_habilitar_no_crea(self):
        with self.assertRaises(PermissionError):
            odoo.crear('res.partner', {'name': 'X'})

    def test_sin_habilitar_no_escribe(self):
        with self.assertRaises(PermissionError):
            odoo.escribir('res.partner', [1], {'depofis_code': '1'})

    def test_modelo_no_permitido(self):
        odoo.habilitar_escritura()
        with self.assertRaises(PermissionError):
            odoo.crear('account.move', {'name': 'X'})
        with self.assertRaises(PermissionError):
            odoo.escribir('product.template', [1], {'name': 'X'})

    def test_campo_no_permitido(self):
        odoo.habilitar_escritura()
        # A un contacto existente no se le cambia la identidad.
        for campo in ('name', 'vat', 'active'):
            with self.assertRaises(PermissionError, msg=campo):
                odoo.escribir('res.partner', [1], {campo: 'X'})
        with self.assertRaises(PermissionError):
            odoo.crear('res.partner', {'name': 'X', 'property_account_receivable_id': 5})

    def test_lectura_rechaza_metodos_de_escritura(self):
        for metodo in ('write', 'create', 'unlink'):
            with self.assertRaises(PermissionError, msg=metodo):
                odoo._execute_kw('res.partner', metodo, [])


class TestEspera(unittest.TestCase):

    def test_corta_si_odoo_no_contesta(self):
        with socket.create_server(('127.0.0.1', 0)) as mudo:     # acepta y no contesta nunca
            url = 'https://127.0.0.1:{}/xmlrpc/2/object'.format(mudo.getsockname()[1])
            inicio = time.time()
            with self.assertRaises(OSError):
                xmlrpc.client.ServerProxy(url, transport=odoo.Conexion(espera=1)).execute_kw()
        self.assertLess(time.time() - inicio, 5)

    def test_limite_por_defecto(self):
        self.assertEqual(odoo.Conexion().make_connection('odoo').timeout, 300)

    def test_sin_respuesta_la_corrida_no_sigue_con_el_siguiente(self):
        filas = []
        escritor = sincronizar.Escritor('aplicacion', None)
        vals = {'depofis_code': '1', 'vat': '1'}
        for error, sigue in ((TimeoutError('timed out'), False), (RuntimeError('dato inválido'), True)):
            conteo = collections.Counter()
            with mock.patch.object(odoo, 'search_count', side_effect=error):
                with contextlib.nullcontext() if sigue else self.assertRaises(TimeoutError):
                    sincronizar.ejecutar_alta_cliente(
                        escritor, {}, vals, [], conteo, mock.Mock(agregar=filas.append))
            self.assertEqual(conteo['error'], 1)
        self.assertEqual([f['accion'] for f in filas], ['error', 'error'])     # las dos quedan a la vista


if __name__ == '__main__':
    unittest.main()
