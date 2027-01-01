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
        escritor = sincronizar.Escritor('aplicacion', None)
        vals = {'depofis_code': '1', 'vat': '1'}
        concepto = mock.Mock(codigo=1, detalle='x', us_del=None, grupo=None, gravado='S', importe=1, calcula=None)
        dos = mock.Mock(conceptos=lambda: [concepto, concepto])
        casos = {
            'alta': lambda pub: sincronizar.ejecutar_alta_cliente(
                escritor, {}, vals, [], collections.Counter(), pub),
            'vincular': lambda pub: sincronizar.ejecutar_vincular(
                escritor, {}, 1, vals, '', collections.Counter(), pub),
            'conceptos': lambda pub: sincronizar.procesar_conceptos(dos, escritor, pub),
        }
        for caso, correr in casos.items():
            for error, filas_con_error in ((TimeoutError('timed out'), 1),
                                           (RuntimeError('dato inválido'), 2 if caso == 'conceptos' else 1)):
                with self.subTest(caso=caso, error=error), \
                        mock.patch.multiple(odoo, search_read=mock.Mock(return_value=[]),
                                            search_count=mock.Mock(side_effect=error),
                                            read=mock.Mock(side_effect=error)), \
                        mock.patch.object(sincronizar, 'verificar_impuestos'):
                    filas = []
                    corta = isinstance(error, TimeoutError)
                    with self.assertRaises(TimeoutError) if corta else contextlib.nullcontext():
                        correr(mock.Mock(agregar=filas.append))
                    self.assertEqual([f['accion'] for f in filas], ['error'] * filas_con_error)   # queda a la vista


if __name__ == '__main__':
    unittest.main()
