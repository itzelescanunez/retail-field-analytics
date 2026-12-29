import hmac

import streamlit as st


def _credenciales():
    """Credenciales de secrets.toml, o None si no están configuradas."""
    try:
        return st.secrets["LOGIN_USER"], st.secrets["LOGIN_PASSWORD"]
    except (KeyError, FileNotFoundError):
        return None


def _iguales(a, b):
    return hmac.compare_digest(str(a or "").encode(), str(b).encode())


def check_password():
    """Pide login solo si hay credenciales; sin ellas corre en modo demo."""
    if st.session_state.get("authenticated"):
        return True

    credenciales = _credenciales()
    if credenciales is None:
        return True

    st.markdown("""
        <style>
            [data-testid="stSidebar"] { display: none; }
            [data-testid="collapsedControl"] { display: none; }
        </style>
    """, unsafe_allow_html=True)
    st.title("Retail Field Analytics")
    st.subheader("Iniciar sesión")

    with st.form("login"):
        usuario = st.text_input("Usuario")
        password = st.text_input("Contraseña", type="password")
        submit = st.form_submit_button("Entrar")

    if submit:
        usuario_ok = _iguales(usuario, credenciales[0])
        password_ok = _iguales(password, credenciales[1])
        if usuario_ok and password_ok:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Usuario o contraseña incorrectos")
    st.stop()
