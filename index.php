<!DOCTYPE html>
<html lang="es">

<head>
    <title>Gelato Artesanal</title>

    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">

    <!-- Bootstrap -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" rel="stylesheet">

    <!-- Bootstrap Icons -->
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">

    <!-- CSS propio -->
    <link rel="stylesheet" href="style.css">
</head>

<body>

    <!-- Navbar -->
    <nav class="navbar navbar-expand-sm bg-dark navbar-dark">

        <div class="container-fluid">

            <a class="navbar-brand" href="index.php">Gelato Artesanal</a>

            <button class="navbar-toggler"
                    type="button"
                    data-bs-toggle="collapse"
                    data-bs-target="#collapsibleNavbar">

                <span class="navbar-toggler-icon"></span>

            </button>

            <div class="collapse navbar-collapse" id="collapsibleNavbar">

                <ul class="navbar-nav">

                    <li class="nav-item dropdown">

                        <a class="nav-link dropdown-toggle"
                           href="#"
                           role="button"
                           data-bs-toggle="dropdown">

                            Empresa

                        </a>

                        <ul class="dropdown-menu">

                            <li>
                                <a class="dropdown-item" href="empresa.php">
                                    Quienes Somos
                                </a>
                            </li>

                            <li>
                                <a class="dropdown-item" href="#">
                                    Nuestro Equipo
                                </a>
                            </li>

                            <li>
                                <a class="dropdown-item" href="#">
                                    Mision
                                </a>
                            </li>

                        </ul>

                    </li>

                    <li class="nav-item">
                        <a class="nav-link" href="servicios.php">
                            Servicios
                        </a>
                    </li>

                    <li class="nav-item">
                        <a class="nav-link" href="tienda-segura.php">
                            Productos
                        </a>
                    </li>

                    <li class="nav-item">
                        <a class="nav-link" href="contactos.php">
                            Contacto
                        </a>
                    </li>

                </ul>

            </div>

            <a class="btn btn-outline-info" href="tienda-segura.php#login">Acceder a mi cuenta</a>

        </div>

    </nav>


    <!-- Contenido principal -->
    <div class="container-fluid p-4"
         style="background-color: turquoise; min-height: 500px;">

        <h1>Helados artesanales</h1>

        <p>Bienvenido a Gelato Artesanal</p>

        <a href="empresa.php">Ir a Empresa</a><br>

        <a href="servicios.php">Ir a Servicios</a><br>

        <a href="tienda-segura.php">Ir a Productos</a><br>
        <a href="tienda-segura.php">Tienda y pedidos seguros</a><br>

        <a href="contactos.php">Ir a Contacto</a><br>

    </div>


    <!-- Footer -->
    <div class="container-fluid bg-dark p-3">

        <div class="row">

            <div class="col-4"></div>

            <div class="col-4 text-center text-white">

                <strong>Gelato Artesanal · 2026</strong>

            </div>

            <div class="col-4"></div>

        </div>

    </div>


    <!-- Modal -->
    <div class="modal fade" id="myModal">

        <div class="modal-dialog">

            <div class="modal-content">

                <!-- Modal Header -->
                <div class="modal-header">

                    <h4 class="modal-title">
                        Autenticacion
                    </h4>

                    <button type="button"
                            class="btn-close"
                            data-bs-dismiss="modal">
                    </button>

                </div>


                <!-- Modal body -->
                <div class="modal-body">

                    <a href="tienda-segura.php#login">Iniciar sesión de forma segura</a>

                </div>


                <!-- Modal footer -->
                <div class="modal-footer">

                    <button type="button"
                            class="btn btn-danger"
                            data-bs-dismiss="modal">

                        Cerrar

                    </button>

                </div>

            </div>

        </div>

    </div>


    <!-- Bootstrap JS -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js"></script>

    <!-- JS propio -->
    <script src="js/app.js"></script>

</body>

</html>