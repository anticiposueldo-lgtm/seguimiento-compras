import streamlit as st
import pandas as pd
import requests

st.set_page_config(page_title="Seguimiento Cierre Anual", layout="wide")
st.title("📊 Panel de Compras y Pagos")

WEB_APP_URL = "https://script.google.com/macros/s/AKfycbwa7cAXO7G-I234OSo1C0xKLIz7xeF85YvabqlFOqaaUMGM7NEFfFkolIyZtVW3COsqNQ/exec"


@st.cache_data(ttl=20, show_spinner="Cargando datos de la planilla...")
def obtener_datos(sheet_name):
    try:
        url = f"{WEB_APP_URL}?action=getData&sheet={sheet_name}"
        response = requests.get(url)
        return pd.DataFrame(response.json())
    except Exception as e:
        st.error(f"Error al conectar con la hoja {sheet_name}: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=60, show_spinner=False)
def buscar_proveedor(codigo):
    try:
        url = f"{WEB_APP_URL}?action=getProveedor&codigo={codigo}"
        response = requests.get(url)
        data = response.json()
        return data.get("razonSocial", "")
    except:
        return ""


def guardar_fila(sheet_name, values, n_orden=None, nuevo_estado=None):
    try:
        payload = {
            "action": "appendRow",
            "sheet": sheet_name,
            "values": values,
            "nOrden": n_orden,
            "nuevoEstado": nuevo_estado,
        }
        response = requests.post(WEB_APP_URL, json=payload)
        obtener_datos.clear()
        return response.json()
    except Exception as e:
        st.error(f"Error al guardar: {e}")
        return None


def eliminar_fila(sheet_name, orden):
    try:
        payload = {"action": "deleteRow", "sheet": sheet_name, "orden": orden}
        response = requests.post(WEB_APP_URL, json=payload)
        obtener_datos.clear()
        return response.json()
    except Exception as e:
        st.error(f"Error al eliminar: {e}")
        return None


def actualizar_monto_factura(n_orden, n_factura, nuevo_monto):
    try:
        payload = {
            "action": "updateMontoFactura",
            "nOrden": str(n_orden),
            "nFactura": str(n_factura),
            "nuevoMonto": float(nuevo_monto),
        }
        response = requests.post(WEB_APP_URL, json=payload)
        obtener_datos.clear()
        return response.json()
    except Exception as e:
        st.error(f"Error al actualizar el monto: {e}")
        return None
menu = st.sidebar.radio("Secciones", ["Compras", "Facturas", "Tesorería", "Reportes"])

# ==========================================
# 1. SECCIÓN COMPRAS
# ==========================================
if menu == "Compras":
    st.header("📝 Registro de Órdenes de Compra")

    # Mostrar mensaje guardado de la ejecución anterior (si existe) y limpiarlo
    if "mensaje_compras" not in st.session_state:
        st.session_state.mensaje_compras = None
    if "tipo_mensaje_compras" not in st.session_state:
        st.session_state.tipo_mensaje_compras = "success"

    if st.session_state.mensaje_compras:
        if st.session_state.tipo_mensaje_compras == "success":
            st.success(st.session_state.mensaje_compras)
        elif st.session_state.tipo_mensaje_compras == "info":
            st.info(st.session_state.mensaje_compras)
        st.session_state.mensaje_compras = None

    # Cargar datos actuales de COMPRAS y FACTURAS
    df_compras_actual = obtener_datos("COMPRAS")
    df_facturas_actual = obtener_datos("FACTURAS")
    col_oc_fac = df_facturas_actual.columns[0] if not df_facturas_actual.empty else None

    # 1. Inicializar variables en session_state si no existen
    if "input_n_orden" not in st.session_state:
        st.session_state.input_n_orden = ""
    if "input_n_proveedor" not in st.session_state:
        st.session_state.input_n_proveedor = ""
    if "input_monto" not in st.session_state:
        st.session_state.input_monto = 0.0
    if "ultima_orden_cargada" not in st.session_state:
        st.session_state.ultima_orden_cargada = None

    # 2. Limpiar campos ANTES de instanciar cualquier widget
    if st.session_state.get("limpiar_campos_compras", False):
        st.session_state.input_n_orden = ""
        st.session_state.input_n_proveedor = ""
        st.session_state.input_monto = 0.0
        st.session_state.ultima_orden_cargada = None
        st.session_state.limpiar_campos_compras = False

    n_orden = st.text_input("NUMERO ORDEN DE COMPRAS", key="input_n_orden")
    orden_limpia = str(n_orden).strip()

    # Buscar estado desde facturas si aplica
    estado_desde_facturas = ""
    if orden_limpia and not df_facturas_actual.empty and col_oc_fac:
        match_fac = df_facturas_actual[
            df_facturas_actual[col_oc_fac].astype(str).str.strip() == orden_limpia
        ]
        if not match_fac.empty:
            col_est_fac = next(
                (c for c in match_fac.columns if "ESTADO" in c.upper()),
                match_fac.columns[5] if len(match_fac.columns) > 5 else None,
            )
            if col_est_fac:
                estado_desde_facturas = str(match_fac.iloc[-1].get(col_est_fac, "")).strip()

    # Buscar orden existente en COMPRAS
    orden_existente = None
    default_n_prov = ""
    default_monto = 0.0
    default_estado = "Pendiente"

    if orden_limpia and not df_compras_actual.empty and "NUMERO ORDEN DE COMPRAS" in df_compras_actual.columns:
        match = df_compras_actual[
            df_compras_actual["NUMERO ORDEN DE COMPRAS"].astype(str).str.strip() == orden_limpia
        ]
        if not match.empty:
            fila_encontrada = match.iloc[0]
            if str(fila_encontrada.get("PROVEEDOR", "")).strip().upper() != "ANULADO":
                orden_existente = fila_encontrada
                default_n_prov = str(orden_existente.get("N PROVEEDOR", "")).strip()
                try:
                    default_monto = float(orden_existente.get("MONTO", 0.0) or 0.0)
                except (ValueError, TypeError):
                    default_monto = 0.0

                if estado_desde_facturas in ["Parcial", "Cerrada", "Pendiente"]:
                    default_estado = estado_desde_facturas
                else:
                    default_estado = str(orden_existente.get("ESTADO", "Pendiente") or "Pendiente")

    # Sincronizar autocompletado si cambia el número de orden consultado
    if orden_limpia != st.session_state.ultima_orden_cargada:
        st.session_state.ultima_orden_cargada = orden_limpia
        if orden_existente is not None:
            st.session_state.input_n_proveedor = default_n_prov
            st.session_state.input_monto = default_monto
        elif not orden_limpia:
            st.session_state.input_n_proveedor = ""
            st.session_state.input_monto = 0.0

    estados_disponibles = ["Pendiente", "Anulada"]
    idx_estado = estados_disponibles.index(default_estado) if default_estado in estados_disponibles else 0

    fecha = st.date_input("FECHA")
    n_proveedor = st.text_input("N PROVEEDOR", key="input_n_proveedor")

    nombre_proveedor_auto = ""
    if n_proveedor:
        nombre_proveedor_auto = buscar_proveedor(n_proveedor)
        if not nombre_proveedor_auto:
            nombre_proveedor_auto = "PROVEEDOR NO ENCONTRADO"

    proveedor = st.text_input("PROVEEDOR", value=nombre_proveedor_auto)
    monto = st.number_input("MONTO", min_value=0.0, format="%.2f", key="input_monto")
    estado = st.selectbox("ESTADO", estados_disponibles, index=idx_estado)

    if orden_existente is not None:
        st.warning(
            f"⚠️ La Orden N° **{n_orden}** ya se encuentra registrada en la planilla. "
            f"Estado actual: **{default_estado}**"
        )
        if st.button("🗑️ Anular / Limpiar este Registro"):
            res = eliminar_fila("COMPRAS", str(n_orden))
            if res and res.get("status") == "deleted":
                st.session_state.mensaje_compras = f"¡Orden N° {n_orden} anulada correctamente!"
                st.session_state.tipo_mensaje_compras = "info"
                st.session_state.limpiar_campos_compras = True
                st.rerun()
    else:
        if st.button("Guardar Orden de Compra"):
            if n_orden:
                valores = [
                    str(n_orden),
                    str(fecha),
                    str(n_proveedor),
                    str(proveedor),
                    float(monto),
                    str(estado),
                ]
                resultado = guardar_fila("COMPRAS", valores)
                if resultado:
                    st.session_state.mensaje_compras = f"¡Orden de Compra {n_orden} guardada exitosamente!"
                    st.session_state.tipo_mensaje_compras = "success"
                    st.session_state.limpiar_campos_compras = True
                    st.rerun()
            else:
                st.warning("Por favor completa al menos el Número de Orden de Compras.")
# ==========================================
# 2. SECCIÓN FACTURAS
# ==========================================
elif menu == "Facturas":
    st.header("📄 Gestión de Facturas")
    df_compras = obtener_datos("COMPRAS")
    df_facturas = obtener_datos("FACTURAS")
    
    if not df_compras.empty and "NUMERO ORDEN DE COMPRAS" in df_compras.columns:
        df_validas = df_compras[df_compras["PROVEEDOR"].astype(str) != "ANULADO"]
        lista_ordenes = df_validas["NUMERO ORDEN DE COMPRAS"].astype(str).tolist()
        n_orden_buscar = st.selectbox("Seleccione el N° de Orden de Compra:", [""] + lista_ordenes)
        
        if n_orden_buscar and n_orden_buscar != "":
            datos_orden = df_validas[df_validas["NUMERO ORDEN DE COMPRAS"].astype(str) == n_orden_buscar].iloc[0]
            estado_actual_fac = "Pendiente"
            total_facturado_previo = 0.0
            match_facs = pd.DataFrame()
            
            if not df_facturas.empty:
                col_oc_fac = df_facturas.columns[0]
                match_facs = df_facturas[df_facturas[col_oc_fac].astype(str).str.strip() == str(n_orden_buscar).strip()]
                if not match_facs.empty:
                    col_est = next((c for c in match_facs.columns if "ESTADO" in c.upper()), match_facs.columns[5] if len(match_facs.columns) > 5 else None)
                    if col_est:
                        estado_actual_fac = str(match_facs.iloc[-1].get(col_est, "Pendiente"))
                    col_monto_f = next((c for c in match_facs.columns if "MONTO FACTURA" in c.upper() or "MONTO COMP" in c.upper()), match_facs.columns[8] if len(match_facs.columns) > 8 else None)
                    if col_monto_f:
                        for _, f_row in match_facs.iterrows():
                            try:
                                total_facturado_previo += float(f_row.get(col_monto_f, 0.0))
                            except:
                                pass
                                
            monto_compra_total = float(datos_orden.get('MONTO', 0.0) if pd.notnull(datos_orden.get('MONTO')) else 0.0)
            monto_disponible = monto_compra_total - total_facturado_previo
            if monto_disponible < 0:
                monto_disponible = 0.0
                
            st.info("Datos recuperados de la Orden de Compra:")
            col1, col2, col3 = st.columns(3)
            col1.write(f"**Proveedor:** {datos_orden.get('PROVEEDOR', '')}")
            monto_compra_fmt = f"${monto_compra_total:,.2f}"
            col2.write(f"**Monto Compra:** {monto_compra_fmt}")
            col3.write(f"**Estado Actual:** {estado_actual_fac}")
            
            if total_facturado_previo > 0:
                st.warning(f"⚠️ Ya se facturó un total de **${total_facturado_previo:,.2f}** para esta orden.")
            st.markdown(f"### 💵 Monto disponible para facturar: **${monto_disponible:,.2f}**")
            
            accion_factura = st.radio(
                "Operación a realizar:",
                ["Cargar Nueva Factura", "Modificar Monto de Factura Existente"],
                horizontal=True
            )
            
            if accion_factura == "Cargar Nueva Factura":
                with st.form("form_facturas", clear_on_submit=True):
                    st.subheader("Completar datos de Facturación y Estado")
                    n_factura = st.text_input("N° de Factura")
                    fecha_comprobante = st.date_input("Fecha de Comprobante")
                    monto_factura = st.number_input(
                        "Monto Factura",
                        min_value=0.0,
                        max_value=float(monto_disponible) if monto_disponible > 0 else 0.0,
                        value=min(100.0, monto_disponible) if monto_disponible > 0 else 0.0,
                        format="%.2f"
                    )
                    fecha_vencimiento = st.date_input("Fecha de Vencimiento")
                    nuevo_estado_compra = st.selectbox("Actualizar Estado de la Orden de Compra:", ["Parcial", "Cerrada", "Pendiente"])
                    submit_factura = st.form_submit_button("Guardar Datos de Factura")
                    
                    if submit_factura:
                        if nuevo_estado_compra == "Cerrada":
                            monto_disponible = 0.0
                        valores_fila = [
                            str(datos_orden.get("NUMERO ORDEN DE COMPRAS", "")),
                            str(datos_orden.get("FECHA", "")),
                            str(datos_orden.get("N PROVEEDOR", "")),
                            str(datos_orden.get("PROVEEDOR", "")),
                            float(monto_compra_total),
                            str(nuevo_estado_compra),
                            str(n_factura),
                            str(fecha_comprobante),
                            float(monto_factura),
                            str(fecha_vencimiento)
                        ]
                        guardar_fila("FACTURAS", valores_fila, n_orden=n_orden_buscar, nuevo_estado=nuevo_estado_compra)
                        st.success("¡Datos de factura guardados y estado de compra actualizado correctamente!")
                        st.rerun()

            elif accion_factura == "Modificar Monto de Factura Existente":
                st.subheader("✏️ Modificar Monto de Factura")
                if match_facs.empty:
                    st.info("Esta Orden de Compra aún no tiene facturas cargadas para modificar.")
                else:
                    lista_facs_oc = [
                        str(row.iloc[6]).strip()
                        for _, row in match_facs.iterrows()
                        if len(row) > 6 and str(row.iloc[6]).strip() != ""
                    ]
                    n_fac_modificar = st.selectbox("Seleccione el N° de Factura a modificar:", [""] + lista_facs_oc)
                    
                    if n_fac_modificar:
                        df_tesoreria_check = obtener_datos("TESORERIA")
                        en_tesoreria = False
                        if not df_tesoreria_check.empty and len(df_tesoreria_check.columns) > 6:
                            facs_en_teso = df_tesoreria_check.iloc[:, 6].astype(str).str.strip().tolist()
                            if str(n_fac_modificar).strip() in facs_en_teso:
                                en_tesoreria = True
                        
                        if en_tesoreria:
                            st.error(f"🚫 La factura **N° {n_fac_modificar}** ya se encuentra registrada en **Tesorería**. No se puede modificar su monto.")
                        else:
                            fila_fac_sel = match_facs[match_facs.iloc[:, 6].astype(str).str.strip() == str(n_fac_modificar).strip()].iloc[0]
                            monto_actual_fac = float(fila_fac_sel.iloc[8]) if len(fila_fac_sel) > 8 and pd.notnull(fila_fac_sel.iloc[8]) else 0.0
                            fecha_comp_actual = str(fila_fac_sel.iloc[7]) if len(fila_fac_sel) > 7 else "-"
                            fecha_venc_actual = str(fila_fac_sel.iloc[9]) if len(fila_fac_sel) > 9 else "-"
                            max_permitido_mod = monto_disponible + monto_actual_fac
                            
                            st.caption(f"Fecha Comprobante: **{fecha_comp_actual}** | Vencimiento: **{fecha_venc_actual}** | Monto Actual: **${monto_actual_fac:,.2f}**")
                            
                            with st.form("form_modificar_monto_fac"):
                                nuevo_monto_fac = st.number_input(
                                    "Nuevo Monto de la Factura:",
                                    min_value=0.0,
                                    max_value=float(max_permitido_mod),
                                    value=float(monto_actual_fac),
                                    format="%.2f"
                                )
                                btn_actualizar_monto = st.form_submit_button("💾 Actualizar Monto")
                                
                                if btn_actualizar_monto:
                                    res_upd = actualizar_monto_factura(n_orden_buscar, n_fac_modificar, nuevo_monto_fac)
                                    if res_upd and res_upd.get("status") == "updated":
                                        st.success(f"¡Monto de la factura N° {n_fac_modificar} actualizado a ${nuevo_monto_fac:,.2f}!")
                                        st.rerun()
                                    else:
                                        st.error("No se pudo actualizar el monto en la planilla. Verifica el script de Google.")

# ==========================================
# 3. SECCIÓN TESORERÍA
# ==========================================
elif menu == "Tesorería":
    st.header("💰 Gestión de Tesorería")
    df_facturas = obtener_datos("FACTURAS")
    df_tesoreria = obtener_datos("TESORERIA")

    if not df_facturas.empty:
        col_oc_facturas = df_facturas.columns[0]
        lista_ordenes = df_facturas[col_oc_facturas].astype(str).unique().tolist()
        n_orden_teso = st.selectbox("Seleccione el N° de Orden de Compra para Tesorería:", [""] + lista_ordenes)

        if n_orden_teso and n_orden_teso != "":
            facturas_orden = df_facturas[df_facturas[col_oc_facturas].astype(str) == n_orden_teso]
            facturas_pendientes = []

            for _, fac in facturas_orden.iterrows():
                n_fac = str(fac.iloc[6]) if len(fac) > 6 else ""
                monto_f_total = 0.0
                try:
                    monto_f_total = float(fac.iloc[8]) if len(fac) > 8 and pd.notnull(fac.iloc[8]) else 0.0
                except:
                    monto_f_total = 0.0

                pagada_total = False
                total_pagado_acumulado = 0.0
                if not df_tesoreria.empty and n_fac:
                    for _, p in df_tesoreria.iterrows():
                        try:
                            p_n_fac = str(p.iloc[6]).strip() if len(p) > 6 else ""
                            if p_n_fac == str(n_fac).strip():
                                total_pagado_acumulado += float(p.iloc[8]) if len(p) > 8 and pd.notnull(p.iloc[8]) else 0.0
                        except:
                            pass

                if monto_f_total > 0 and total_pagado_acumulado >= monto_f_total:
                    pagada_total = True

                if not pagada_total and n_fac:
                    fac_dict = fac.to_dict()
                    fac_dict["_MONTO_REAL"] = monto_f_total
                    fac_dict["_N_FAC_REAL"] = n_fac
                    facturas_pendientes.append(fac_dict)

            if not facturas_pendientes:
                st.success("✅ ¡Todas las facturas asociadas a esta Orden de Compra ya han sido pagadas en su totalidad!")
            else:
                lista_n_facturas = [str(f.get("_N_FAC_REAL", "")) for f in facturas_pendientes]
                n_factura_seleccionada = st.selectbox("Seleccione el N° de Factura a pagar:", [""] + lista_n_facturas)

                if n_factura_seleccionada and n_factura_seleccionada != "":
                    datos_factura = next(f for f in facturas_pendientes if str(f.get("_N_FAC_REAL", "")) == n_factura_seleccionada)
                    monto_fac_val = datos_factura.get("_MONTO_REAL", 0.0)

                    monto_pagado_previo = 0.0
                    if not df_tesoreria.empty:
                        for _, p in df_tesoreria.iterrows():
                            try:
                                p_n_fac = str(p.iloc[6]).strip() if len(p) > 6 else ""
                                if p_n_fac == str(n_factura_seleccionada).strip():
                                    monto_pagado_previo += float(p.iloc[8]) if len(p) > 8 and pd.notnull(p.iloc[8]) else 0.0
                            except:
                                pass

                    monto_restante = monto_fac_val - monto_pagado_previo
                    if monto_restante < 0:
                        monto_restante = 0.0

                    proveedor_nombre = ""
                    for col_key in datos_factura.keys():
                        if "PROVEEDOR" in str(col_key).upper() and "N" not in str(col_key).upper():
                            proveedor_nombre = str(datos_factura.get(col_key, ""))
                            break
                    if not proveedor_nombre and len(datos_factura) > 3:
                        proveedor_nombre = str(list(datos_factura.values())[3])

                    st.info(f"**Proveedor:** {proveedor_nombre} | **Monto Total Factura:** ${monto_fac_val:,.2f}")
                    if monto_pagado_previo > 0:
                        st.warning(f"⚠️ Esta factura ya tiene pagos parciales registrados por un total de **${monto_pagado_previo:,.2f}**.")
                    st.markdown(f"### 💵 El saldo restante a pagar de esta Factura es: **${monto_restante:,.2f}**")

                    with st.form("form_tesoreria", clear_on_submit=False):
                        st.subheader("Completar datos de Pago")
                        fecha_pago = st.date_input("Fecha de Pago")
                        n_orden_pago = st.text_input("N° Orden de Pago")
                        medio_pago = st.selectbox("Medio de Pago", ["Transferencia", "Cheque", "Efectivo", "Compensación"])
                        banco_pago = st.text_input("Banco")
                        fecha_debito_cheque = st.date_input("Fecha Débito / Cheque")
                        
                        # Opción de Pago Parcial o Total devuelta y funcional
                        tipo_pago = st.selectbox("Tipo de Pago", ["Pago Parcial", "Pago Total"])
                        
                        # Valor inicial predeterminado según el tipo elegido
                        valor_defecto = float(monto_restante) if tipo_pago == "Pago Total" else 0.0
                        
                        monto_a_pagar = st.number_input(
                            "Monto a Pagar en esta Operación", 
                            min_value=0.0, 
                            max_value=float(monto_restante), 
                            value=float(valor_defecto), 
                            format="%.2f"
                        )
                        
                        submit_teso = st.form_submit_button("Guardar Datos de Tesorería")

                        if submit_teso:
                            val_list = list(datos_factura.values())
                            c_orden = str(val_list[0]) if len(val_list) > 0 else ""
                            c_fecha = str(val_list[1]) if len(val_list) > 1 else ""
                            c_n_prov = str(val_list[2]) if len(val_list) > 2 else ""
                            c_prov = str(proveedor_nombre)
                            c_monto_oc = 0.0
                            try:
                                c_monto_oc = float(val_list[4]) if len(val_list) > 4 and pd.notnull(val_list[4]) else 0.0
                            except:
                                pass
                            c_estado = str(val_list[5]) if len(val_list) > 5 else ""
                            c_n_fac = str(n_factura_seleccionada)
                            c_f_comp = str(val_list[7]) if len(val_list) > 7 else ""
                            c_f_venc = str(val_list[9]) if len(val_list) > 9 else ""

                            # Se asegura estrictamente que el valor enviado sea el de la casilla (monto_a_pagar)
                            monto_final_operacion = float(monto_restante) if tipo_pago == "Pago Total" else float(monto_a_pagar)

                            valores_teso = [
                                str(c_orden),                        # 0
                                str(c_fecha),                        # 1
                                str(c_n_prov),                       # 2
                                str(c_prov),                         # 3
                                float(c_monto_oc),                   # 4
                                str(c_estado),                       # 5
                                str(c_n_fac),                        # 6
                                str(c_f_comp),                       # 7
                                float(monto_final_operacion),        # 8 -> ¡Aquí se va el monto exacto escrito/seleccionado!
                                str(c_f_venc),                       # 9
                                str(fecha_pago),                     # 10
                                str(n_orden_pago),                   # 11
                                str(medio_pago),                     # 12
                                str(banco_pago),                     # 13
                                str(fecha_debito_cheque)             # 14
                            ]

                            resultado_guardado = guardar_fila("TESORERIA", valores_teso)
                            
                            if resultado_guardado is not None:
                                st.success(f"¡Pago registrado con éxito por un monto de ${float(monto_final_operacion):,.2f}!")
                                st.rerun()
                            else:
                                st.error("❌ Error al guardar en Google Sheets. Comprueba la conexión con el servidor.")

# ==========================================
# 4. SECCIÓN REPORTES
# ==========================================
elif menu == "Reportes":
    st.header("📈 Módulo de Reportes Financieros")
    
    tipo_reporte = st.selectbox("Seleccione el Reporte a Consultar:", [
        "REPORTE OC",
        "REPORTE FACTURAS",
        "REPORTE COMPROBANTES POR VENCIMIENTO",
        "TESORERÍA - PAGOS (Cheque, Banco y Fecha)",
        "TESORERÍA - Pagos Ordenados y Acumulados por Mes de Débito",
        "CONSOLIDADO GENERAL - Suma de Saldos y Cheques de Tesorería"
    ])
    
    st.markdown("---")
    st.markdown("### Municipalidad de Sunchales - Seguimiento Financiero")
    st.markdown(f"#### Reporte: {tipo_reporte}")
    
    if tipo_reporte == "TESORERÍA - PAGOS (Cheque, Banco y Fecha)":
        df_raw = obtener_datos("TESORERIA")
        if not df_raw.empty:
            cols_deseadas = []
            for c in df_raw.columns:
                c_up = str(c).upper()
                if any(x in c_up for x in ["PROVEEDOR", "PAGADO", "MONTO", "MEDIO", "BANCO", "DÉBITO", "DEBITO", "CHEQUE", "FACTURA", "ORDEN"]):
                    cols_deseadas.append(c)
            df_rep = df_raw[cols_deseadas].copy() if cols_deseadas else df_raw.copy()
        else:
            df_rep = pd.DataFrame()
            
    elif tipo_reporte == "TESORERÍA - Pagos Ordenados y Acumulados por Mes de Débito":
        df_raw = obtener_datos("TESORERIA")
        if not df_raw.empty:
            col_monto = next((c for c in df_raw.columns if any(k in str(c).upper() for k in ["PAGADO", "MONTO"])), df_raw.columns[8] if len(df_raw.columns) > 8 else None)
            col_fdeb = next((c for c in df_raw.columns if any(k in str(c).upper() for k in ["DÉBITO", "DEBITO", "CHEQUE"])), df_raw.columns[14] if len(df_raw.columns) > 14 else None)
            
            if col_monto and col_fdeb:
                df_temp = df_raw.copy()
                primera_c = df_temp.columns[0]
                df_temp = df_temp[
                    df_temp[primera_c].notna() & 
                    (df_temp[primera_c].astype(str).str.strip() != "") & 
                    (df_temp[primera_c].astype(str).str.strip() != "0") & 
                    (df_temp[primera_c].astype(str).str.lower() != "nan")
                ].copy()
                
                df_temp["_MONTO_NUM"] = pd.to_numeric(df_temp[col_monto], errors='coerce').fillna(0.0)
                df_temp["_DT"] = pd.to_datetime(df_temp[col_fdeb], errors='coerce')
                df_temp["MES_DEBITO"] = df_temp["_DT"].dt.to_period('M').astype(str)
                df_temp = df_temp[df_temp["MES_DEBITO"] != "NaT"].copy()
                
                df_rep = df_temp.groupby("MES_DEBITO")["_MONTO_NUM"].sum().reset_index()
                df_rep.columns = ["Mes de Débito", "Total Pagado"]
                df_rep = df_rep.sort_values(by="Mes de Débito")
            else:
                df_rep = pd.DataFrame()
        else:
            df_rep = pd.DataFrame()
            
    elif tipo_reporte == "CONSOLIDADO GENERAL - Suma de Saldos y Cheques de Tesorería":
        df_oc = obtener_datos("REPORTE OC")
        df_fac = obtener_datos("REPORTE FACTURAS")
        df_t = obtener_datos("TESORERIA")
        
        # 1. Suma de Columna J (índice 9) en Reporte OC
        total_oc_j = 0.0
        if not df_oc.empty:
            primera_oc = df_oc.columns[0]
            df_oc_limpio = df_oc[df_oc[primera_oc].notna() & (df_oc[primera_oc].astype(str).str.strip() != "") & (df_oc[primera_oc].astype(str).str.strip() != "0")].copy()
            col_j = df_oc_limpio.columns[9] if len(df_oc_limpio.columns) > 9 else None
            if col_j:
                total_oc_j = pd.to_numeric(df_oc_limpio[col_j], errors='coerce').fillna(0.0).sum()
                
        # 2. Suma de Columna G (índice 6) en Reporte Facturas
        total_fac_g = 0.0
        if not df_fac.empty:
            primera_fac = df_fac.columns[0]
            df_fac_limpio = df_fac[df_fac[primera_fac].notna() & (df_fac[primera_fac].astype(str).str.strip() != "") & (df_fac[primera_fac].astype(str).str.strip() != "0")].copy()
            col_g = df_fac_limpio.columns[6] if len(df_fac_limpio.columns) > 6 else None
            if col_g:
                total_fac_g = pd.to_numeric(df_fac_limpio[col_g], errors='coerce').fillna(0.0).sum()
                
        # 3. Suma de Columna I (Pagado) en Tesorería solo si Columna M es "Cheque"
        total_teso_cheques = 0.0
        if not df_t.empty:
            primera_t = df_t.columns[0]
            df_t_limpio = df_t[df_t[primera_t].notna() & (df_t[primera_t].astype(str).str.strip() != "") & (df_t[primera_t].astype(str).str.strip() != "0")].copy()
            col_pagado = df_t_limpio.columns[8] if len(df_t_limpio.columns) > 8 else None # Columna I
            col_medio = df_t_limpio.columns[12] if len(df_t_limpio.columns) > 12 else None # Columna M
            
            if col_pagado and col_medio:
                for _, row in df_t_limpio.iterrows():
                    medio_val = str(row.get(col_medio, "")).strip().lower()
                    if medio_val == "cheque":
                        val_pago = pd.to_numeric(row.get(col_pagado), errors='coerce')
                        if not pd.isna(val_pago):
                            total_teso_cheques += val_pago

        df_rep = pd.DataFrame([
            {"Concepto Consolidado": "Total Órdenes de Compra", "Importe": total_oc_j},
            {"Concepto Consolidado": "Total Facturas", "Importe": total_fac_g},
            {"Concepto Consolidado": "Total Pagos con Cheque", "Importe": total_teso_cheques}
        ])
    else:
        df_rep = obtener_datos(tipo_reporte)
    
    if not df_rep.empty and tipo_reporte not in ["TESORERÍA - Pagos Ordenados y Acumulados por Mes de Débito", "CONSOLIDADO GENERAL - Suma de Saldos y Cheques de Tesorería"]:
        primera_col = df_rep.columns[0]
        df_rep = df_rep[
            df_rep[primera_col].notna() & 
            (df_rep[primera_col].astype(str).str.strip() != "") & 
            (df_rep[primera_col].astype(str).str.strip() != "0") & 
            (df_rep[primera_col].astype(str).str.lower() != "nan")
        ].copy()
        
        for col in df_rep.columns:
            col_up = str(col).upper()
            if any(k in col_up for k in ["FECHA", "VENCIMIENTO", "DÉBITO", "DEBITO"]):
                df_rep[col] = pd.to_datetime(df_rep[col], errors='coerce').dt.strftime('%d/%m/%Y').fillna(df_rep[col])
        
    totales_dict = {}
    cols_numericas_idx = []
    
    if not df_rep.empty:
        for idx, col in enumerate(df_rep.columns):
            col_up = str(col).upper()
            if any(k in col_up for k in ["MONTO", "PAGADO", "TOTAL", "IMPORTE", "SALDO"]):
                cols_numericas_idx.append(idx)
                vals_num = pd.to_numeric(df_rep[col], errors='coerce').fillna(0.0)
                totales_dict[col] = vals_num.sum()
                df_rep[col] = vals_num.apply(lambda x: f"${x:,.2f}")

    if not df_rep.empty:
        st.dataframe(df_rep, use_container_width=True)
        
        if totales_dict:
            st.markdown("### 📌 Totales del Reporte:")
            cols_totales = st.columns(len(totales_dict))
            for i, (col_nombre, val_total) in enumerate(totales_dict.items()):
                cols_totales[i].metric(label=f"Total {col_nombre}", value=f"${val_total:,.2f}")
        
        csv = df_rep.to_csv(index=False).encode('utf-8')
        st.download_button("📥 Descargar Reporte en Excel (CSV)", csv, f"{tipo_reporte.lower().replace(' ', '_').replace('(', '').replace(')', '')}.csv", "text/csv")
        
        html_table_rows = ""
        for _, row in df_rep.iterrows():
            html_table_rows += "<tr>"
            for idx, val in enumerate(row):
                align_style = "text-align: right;" if idx in cols_numericas_idx else "text-align: left;"
                html_table_rows += f"<td style='{align_style}'>{val}</td>"
            html_table_rows += "</tr>"
            
        html_totales_tr = ""
        if totales_dict and tipo_reporte != "CONSOLIDADO GENERAL - Suma de Saldos y Cheques de Tesorería":
            html_totales_tr = "<tr style='font-weight: bold; background-color: #e9ecef;'>"
            for idx, col in enumerate(df_rep.columns):
                if col in totales_dict:
                    html_totales_tr += f"<td style='text-align: right;'>${totales_dict[col]:,.2f}</td>"
                elif idx == 0:
                    html_totales_tr += "<td style='text-align: left;'>TOTAL GENERAL</td>"
                else:
                    html_totales_tr += "<td style='text-align: left;'></td>"
            html_totales_tr += "</tr>"

        th_headers = "".join([f"<th style='text-align: {'right' if i in cols_numericas_idx else 'center'};'>{c}</th>" for i, c in enumerate(df_rep.columns)])

        html_content = f"""
        <html>
        <head>
            <title>Municipalidad de Sunchales - Reporte</title>
            <style>
                @page {{
                    size: landscape;
                    margin: 10mm;
                }}
                body {{ font-family: Arial, sans-serif; padding: 10px; }}
                h2, h4 {{ text-align: center; color: #333; margin: 5px 0; }}
                table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
                th, td {{ border: 1px solid #bbb; padding: 6px 8px; font-size: 11px; }}
                th {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            <h2>Municipalidad de Sunchales</h2>
            <h4>Seguimiento Financiero - {tipo_reporte}</h4>
            <table>
                <thead><tr>{th_headers}</tr></thead>
                <tbody>
                    {html_table_rows}
                    {html_totales_tr}
                </tbody>
            </table>
            <script>
                window.onload = function() {{
                    window.print();
                }};
            </script>
        </body>
        </html>
        """
        
        st.markdown("---")
        if st.button("🖨️ Imprimir / Guardar como PDF (Horizontal)"):
            st.components.v1.html(html_content, height=600)
    else:
        st.info(f"No hay datos disponibles en el reporte '{tipo_reporte}' o la hoja se encuentra vacía.")
        
