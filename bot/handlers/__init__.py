from . import archives, create, fallback, menu

# Order matters: commands first, catch-all handlers last.
routers = [menu.router, create.router, archives.router, fallback.router]
