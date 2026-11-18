
from django.core.management.base import BaseCommand

from viewing.services import cerrar_sesiones_inactivas


class Command(BaseCommand):
    help = "RNF08: cierra sesiones de reproducción inactivas."

    def add_arguments(self, parser):
        parser.add_argument(
            "--aplicar",
            action="store_true",
            help="Aplica los cierres. Sin esta opción solo simula.",
        )

    def handle(self, *args, **options):
        resultado = cerrar_sesiones_inactivas(
            aplicar=options["aplicar"]
        )

        self.stdout.write(
            f"Simulación: {resultado['simulacion']}"
        )
        self.stdout.write(
            f"Minutos de inactividad: {resultado['minutos_inactividad']}"
        )
        self.stdout.write(
            f"Sesiones candidatas: {resultado['candidatas']}"
        )
        self.stdout.write(
            f"Sesiones cerradas: {resultado['cerradas']}"
        )
        self.stdout.write(
            f"Omitidas por cambios: {resultado['omitidas_por_cambio']}"
        )
