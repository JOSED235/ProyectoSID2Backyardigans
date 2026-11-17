"""Demostraciones de la sustentación para la contratación (RNF04, RNF05).

  python manage.py demo_contratacion concurrencia --email carla@prueba.com
  python manage.py demo_contratacion fallo --email bruno@prueba.com

La cuenta no debe tener una suscripción vigente. Para repetir la demostración,
volver a cargar sql/postgres/01_esquema.sql y 02_datos.sql, o usar otra cuenta.
"""
import threading
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from subscriptions.services import ContratacionRechazada, contratar


class FalloSimulado(Exception):
    pass


def hora():
    return time.strftime('%H:%M:%S')


class Command(BaseCommand):
    help = 'Demuestra dos contrataciones simultáneas o un fallo antes del commit.'

    def add_arguments(self, parser):
        parser.add_argument('caso', choices=['concurrencia', 'fallo'])
        parser.add_argument('--email', required=True)
        parser.add_argument('--plan', default='Básico', help='Nombre del plan a contratar')

    def handle(self, caso, email, plan, **opciones):
        with connection.cursor() as cur:
            cur.execute('SELECT accountId FROM accounts WHERE LOWER(email) = LOWER(%s)', [email])
            cuenta = cur.fetchone()
            cur.execute('SELECT planId FROM plans WHERE name = %s', [plan])
            fila_plan = cur.fetchone()
        if not cuenta or not fila_plan:
            raise CommandError('No existe la cuenta o el plan.')
        account_id, plan_id = cuenta[0], fila_plan[0]

        self.stdout.write(f'Antes:   {self.estado(account_id)}')
        if caso == 'concurrencia':
            self.concurrencia(account_id, plan_id)
        else:
            self.fallo(account_id, plan_id)
        self.stdout.write(f'Después: {self.estado(account_id)}')

    def concurrencia(self, account_id, plan_id):
        # Las dos solicitudes arrancan a la vez. La que obtiene el bloqueo de la cuenta
        # lo mantiene 3 s antes del commit para que se vea que la otra espera.
        barrera = threading.Barrier(2)

        def solicitud(nombre):
            barrera.wait()
            self.stdout.write(f'[{hora()}] {nombre}: inicia')
            try:
                with transaction.atomic():
                    sid = contratar(account_id, plan_id, pago_aprobado=True)
                    self.stdout.write(f'[{hora()}] {nombre}: creó la suscripción {sid}, commit en 3 s')
                    time.sleep(3)
                self.stdout.write(f'[{hora()}] {nombre}: commit')
            except ContratacionRechazada as e:
                self.stdout.write(f'[{hora()}] {nombre}: rechazada: {e}')
            finally:
                connection.close()  # cada hilo usa su propia conexión

        hilos = [threading.Thread(target=solicitud, args=(n,)) for n in ('Solicitud A', 'Solicitud B')]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()

    def fallo(self, account_id, plan_id):
        try:
            with transaction.atomic():
                sid = contratar(account_id, plan_id, pago_aprobado=True)
                self.stdout.write(f'Suscripción {sid} y su pago insertados, falla antes del commit...')
                raise FalloSimulado()
        except FalloSimulado:
            self.stdout.write('Fallo simulado: la transacción se revirtió.')

    def estado(self, account_id):
        with connection.cursor() as cur:
            cur.execute(
                'SELECT COUNT(*) FILTER (WHERE s.endsAt > LOCALTIMESTAMP),'
                '       COUNT(*), COUNT(p.paymentId)'
                ' FROM subscriptions s LEFT JOIN payments p ON p.subscriptionId = s.subscriptionId'
                ' WHERE s.accountId = %s',
                [account_id],
            )
            vigentes, total, pagos = cur.fetchone()
        return f'{vigentes} vigente(s), {total} suscripción(es) en total, {pagos} pago(s)'
