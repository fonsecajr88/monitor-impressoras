import os
import sys
import asyncio
import threading
import customtkinter as ctk
from tkinter import messagebox
from pysnmp.hlapi.v3arch.asyncio import *


# LÓGICA DO PROGRAMA


def carregar_impressoras():
    impressoras = {}
    if getattr(sys, 'frozen', False):
        diretorio_atual = os.path.dirname(sys.executable)
    else:
        diretorio_atual = os.path.dirname(os.path.abspath(__file__))
    caminho_arquivo = os.path.join(diretorio_atual, "impressoras.txt")
    try:
        with open(caminho_arquivo, "r", encoding="utf-8") as arquivo:
            for linha in arquivo:
                if linha.strip() and "," in linha:
                    partes = [p.strip() for p in linha.split(",")]
                    ip = partes[0]
                    local = partes[1]
                    tipo = partes[2].lower() if len(partes) > 2 else "mono"
                    impressoras[ip] = {"local": local, "tipo": tipo}
        return impressoras
    except FileNotFoundError:
        return {}

async def buscar_toner(ip, tipo):
    try:
        snmpEngine = SnmpEngine()
        destino = await UdpTransportTarget.create((ip, 161), timeout=2, retries=1)
        
        
        if tipo == "cor":
            indices = {"C": 1, "M": 2, "Y": 3, "K": 4}
        else:
            indices = {"P": 1}

        niveis = {}
        for nome_cor, idx in indices.items():
            oid_atual = ObjectType(ObjectIdentity(f'1.3.6.1.2.1.43.11.1.1.9.1.{idx}'))
            oid_max = ObjectType(ObjectIdentity(f'1.3.6.1.2.1.43.11.1.1.8.1.{idx}'))
            
            errIn, errSt, errIdx, varBinds = await get_cmd(
                snmpEngine, CommunityData('public'), destino, ContextData(), oid_atual, oid_max
            )
            
            if not errIn and not errSt:
                atual = int(varBinds[0][1])
                maximo = int(varBinds[1][1])
                if atual < 0:
                    niveis[nome_cor] = -1 
                else:
                    niveis[nome_cor] = round((atual / maximo) * 100)
            else:
                return {"erro": "Offline"}
        return {"niveis": niveis}
    except Exception:
        return {"erro": "Falha"}

async def executar_monitoramento_gui():
    setores_criticos = ["UTI", "SALA VERMELHA", "EMERGENCIA", "MATERNIDADE", "CENTRO CIRURGICO", "RECEP", "ALMO MAT MEDICOS", "CENTRO OBSTETRICO", "NUTRICAO", "CLINICA MEDICA", "CLINICA CIRURGICA", "PEDIATRIA", "LACTARIO", "FARMACIA CENTRAL", "NIR"]
    lista_impressoras = carregar_impressoras()
    if not lista_impressoras: return

    avisar_urgente = False
    setores_com_problema = []
    caixa_texto.delete("0.0", "end")
    caixa_texto.tag_config("urgente", foreground="red")
    caixa_texto.tag_config("setor24h", foreground="#E6B31E") 

    for ip, dados in lista_impressoras.items():
        local = dados["local"]
        tipo = dados["tipo"]
        resultado = await buscar_toner(ip, tipo)
        
        nivel_baixo = False
        texto_nivel = ""

        if "erro" in resultado:
            texto_nivel = resultado["erro"]
        else:
            res_formatado = []
            for cor, valor in resultado["niveis"].items():
                if valor < 0: res_formatado.append(f"{cor}:?")
                else:
                    res_formatado.append(f"{cor}:{valor}%")
                    if valor < 15: nivel_baixo = True
            texto_nivel = " ".join(res_formatado)

        eh_24h = any(s.upper() in local.upper() for s in setores_criticos)
        if eh_24h and nivel_baixo:
            avisar_urgente = True
            setores_com_problema.append(local)

        alerta = " ⚠️ [TROCAR]" if nivel_baixo else ""
        linha = f"Local: {local:<25} | IP: {ip:<15} | Nível: {texto_nivel:<22} {alerta}\n"

        if nivel_baixo:
            caixa_texto.insert("end", linha, "urgente")
        elif eh_24h:
            caixa_texto.insert("end", linha, "setor24h")
        else:
            caixa_texto.insert("end", linha)
        caixa_texto.see("end")

    if avisar_urgente:
        messagebox.showwarning("ALERTA", f"Setores 24h com toner baixo:\n\n" + "\n".join(setores_com_problema))

    caixa_texto.insert("end", "\n ✅ Fim da Verificação\n")
    botao_verificar.configure(state="normal", text="Verificar Níveis de Toner")


# INTERFACE GRÁFICA


def rodar_em_segundo_plano():
    asyncio.run(executar_monitoramento_gui())

def iniciar_varredura():
    botao_verificar.configure(state="disabled", text="Aguarde... Lendo rede") 
    caixa_texto.delete("0.0", "end") 
    threading.Thread(target=rodar_em_segundo_plano, daemon=True).start()

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

janela = ctk.CTk()
janela.geometry("850x500")
janela.title("Monitor de Toner - Kyocera")

titulo = ctk.CTkLabel(janela, text="Status das Impressoras", font=("Arial", 20, "bold"))
titulo.pack(pady=20)

caixa_texto = ctk.CTkTextbox(janela, width=800, height=300, font=("Courier New", 12))
caixa_texto.pack(pady=10)

botao_verificar = ctk.CTkButton(janela, text="Verificar Níveis de Toner", command=iniciar_varredura, font=("Arial", 14, "bold"))
botao_verificar.pack(pady=20)

janela.mainloop()