from django.utils.translation import get_language


def labels():
    lang = {"gl": 1, "en": 2}.get(get_language(), 0)
    return {key: values[lang] for key, values in {
        "title": ("Área de socios", "Área de socios", "Members’ area"),
        "home": ("Inicio", "Inicio", "Home"),
        "profile": ("Mi perfil", "O meu perfil", "My profile"),
        "documents": ("Documentación", "Documentación", "Documents"),
        "board": ("Gestión de socios", "Xestión de socios", "Manage members"),
        "password": ("Contraseña", "Contrasinal", "Password"),
        "security": ("Cambiar contraseña", "Cambiar contrasinal", "Change password"),
        "login": ("Acceder", "Acceder", "Sign in"),
        "logout": ("Cerrar sesión", "Pechar sesión", "Sign out"),
        "identity": ("Usuario", "Usuario", "Username"),
        "name": ("Nombre y apellidos", "Nome e apelidos", "Full name"),
        "number": ("Número de socio", "Número de socio", "Member number"),
        "callsign": ("Indicativo", "Indicativo", "Call sign"),
        "phone": ("Teléfono", "Teléfono", "Phone"),
        "address": ("Dirección", "Enderezo", "Address"),
        "save": ("Guardar", "Gardar", "Save"),
        "saved": ("Datos guardados", "Datos gardados", "Changes saved"),
        "add": ("Dar de alta", "Dar de alta", "Add member"),
        "search": ("Buscar", "Buscar", "Search"),
        "suspend": ("Suspender acceso", "Suspender acceso", "Suspend access"),
        "enable": ("Reactivar", "Reactivar", "Reactivate"),
        "inactive": ("Cuenta inactiva", "Conta inactiva", "Inactive account"),
        "failed": ("No se pudo acceder.", "Non se puido acceder.", "Sign-in failed."),
        "empty": ("Sin resultados", "Sen resultados", "No results"),
        "conflict": ("Revisa los datos.", "Revisa os datos.", "Check the details."),
        "download": ("Descargar", "Descargar", "Download"),
        "notice": ("Se registra quién descarga cada documento.", "Rexístrase quen descarga cada documento.", "Document downloads are logged by member."),
    }.items()}
