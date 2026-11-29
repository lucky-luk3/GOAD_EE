#!/usr/bin/env python3
"""Generator for the REDIL3 GOAD lab config.json (redil.local, DC + 2 servers + 2 workstations + Linux).

Cheese company "Redil" - grew from a family business, so it accumulated
misconfigurations. Group names are in English (multi-market), user logins follow
the Spanish standard name.<surname-initial> (e.g. juan.g@redil.local).

Design goals:
  * 5 escalation paths to Domain Admins, each walkable by MANY people (the
    capability lives on department/team groups, not on a single user).
  * Paths CONVERGE (shared intermediate nodes) for a visually attractive graph;
    path E merges into path B at the "Backup Team" node.
  * Every edge is one SharpHound/BloodHound (and GrexID) materialises:
    MemberOf, ReadGMSAPassword, ForceChangePassword, GenericWrite, AddMember,
    GenericAll, WriteDacl, WriteOwner, AddSelf, ADCSESC4.
  * ADCS abuse is a SCOPED ESC4 (PKI Administrators only), never a Domain-Users
    path for everyone.
"""
import json

DOMAIN = "redil.local"
NETBIOS = "REDIL"
BASE = "DC=redil,DC=local"
DOMAIN_PASSWORD = "R3dilQu3s0s-2024"
DC_HOSTNAME = "REDILDC01"

# ---------------------------------------------------------------------------
# Organisational Units — a multi-level tree (not flat), the way a real company
# grows its AD:  REDIL > {Users > <dept>, Admin > {Tier0,IT,Servers}, Groups >
# {Security,Distribution}, ServiceAccounts, SharedAccounts, Contractors, Disabled}
# ---------------------------------------------------------------------------
def ou_dn(*names):
    """Full DN from a top-down OU list, e.g. ('REDIL','Users','Production')."""
    return ",".join(f"OU={n}" for n in reversed(names)) + "," + BASE

# Logical department name -> its OU path (top-down). ou_path(dept) resolves it.
DEPT_PATH = {
    "Management":      ["REDIL", "Users", "Management"],
    "HR":              ["REDIL", "Users", "HR"],
    "Finance":         ["REDIL", "Users", "Finance"],
    "Sales":           ["REDIL", "Users", "Sales"],
    "Purchasing":      ["REDIL", "Users", "Purchasing"],
    "Production":      ["REDIL", "Users", "Production"],
    "Maintenance":     ["REDIL", "Users", "Maintenance"],
    "Warehouse":       ["REDIL", "Users", "Warehouse"],
    "Quality":         ["REDIL", "Users", "Quality"],
    "Marketing":       ["REDIL", "Users", "Marketing"],
    "IT":              ["REDIL", "Admin", "IT"],
    "ITAdmin":         ["REDIL", "Admin", "IT", "Administration"],   # 4th level
    "Tier0":           ["REDIL", "Admin", "Tier0"],
    "Servers":         ["REDIL", "Admin", "Servers"],
    "ServiceAccounts": ["REDIL", "ServiceAccounts"],
    "SharedAccounts":  ["REDIL", "SharedAccounts"],
    "DisabledAccounts": ["REDIL", "Disabled"],
    "Contractors":     ["REDIL", "Contractors"],
    "Groups":          ["REDIL", "Groups", "Security"],
}
DIST_OU = ou_dn("REDIL", "Groups", "Distribution")

def ou_path(dept):
    return ou_dn(*DEPT_PATH[dept])

# Build the OU objects parent-first (ADOrganizationalUnit DSC needs the parent to
# exist), ordered by depth so every parent is created before its children.
_all_ou_paths = set()
for _pl in list(DEPT_PATH.values()) + [["REDIL", "Groups", "Distribution"]]:
    for _i in range(1, len(_pl) + 1):
        _all_ou_paths.add(tuple(_pl[:_i]))
organisation_units = {}
for _pl in sorted(_all_ou_paths, key=lambda t: (len(t), t)):
    organisation_units[_pl[-1]] = {
        "path": ou_dn(*_pl[:-1]) if len(_pl) > 1 else BASE
    }

# ---------------------------------------------------------------------------
# Groups (descriptive English names)
# ---------------------------------------------------------------------------
G = {
    "Tier0 Admins":            "Tier0",
    "Server Administrators":   "IT",
    "Database Administrators": "IT",
    "Backup Team":             "IT",
    "PKI Administrators":      "IT",
    "GPO Managers":            "IT",
    "IT Support":              "IT",
    "Helpdesk Operators":      "IT",
    "OT SCADA Admins":         "Maintenance",
    "Management Board":        "Management",
    "HR Department":           "HR",
    "HR Payroll Admins":       "HR",
    "Finance Department":      "Finance",
    "Sales Department":        "Sales",
    "Purchasing Department":   "Purchasing",
    "Production Operators":    "Production",
    "Maintenance Engineers":   "Maintenance",
    "Warehouse Staff":         "Warehouse",
    "Quality Lab":             "Quality",
    "Marketing Team":          "Marketing",
    "Service Accounts":        "ServiceAccounts",
}
groups = {
    "universal": {},
    "global": {name: {"path": ou_path(ou)} for name, ou in G.items()},
    "domainlocal": {},
}

# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
users = {}
_used = set()

FIRST = ["Juan", "Maria", "Antonio", "Carmen", "Jose", "Ana", "Manuel", "Laura",
         "Francisco", "Isabel", "David", "Sara", "Javier", "Elena", "Daniel",
         "Rosa", "Sergio", "Marta", "Miguel", "Cristina", "Angel", "Nuria",
         "Pedro", "Beatriz", "Luis", "Patricia", "Alberto", "Silvia", "Ruben",
         "Andrea", "Alvaro", "Raquel", "Adrian", "Natalia", "Ivan", "Paula",
         "Victor", "Alicia", "Jorge", "Irene", "Hector", "Lorena", "Ramon",
         "Teresa", "Gonzalo", "Monica", "Emilio", "Sonia", "Ismael", "Vega"]
SUR = ["Lopez", "Diaz", "Ramos", "Gil", "Serrano", "Molina", "Blanco", "Suarez",
       "Nunez", "Iglesias", "Medina", "Cortes", "Santos", "Marin", "Cabrera",
       "Reyes", "Vargas", "Campos", "Vela", "Leon", "Herrera", "Cano",
       "Guerrero", "Rubio", "Soto", "Bravo", "Crespo", "Duran", "Lorenzo",
       "Roman", "Pardo", "Aguilar", "Mora", "Vidal", "Rojas", "Carrasco",
       "Gallego", "Franco", "Montero", "Prieto", "Calvo", "Navarro", "Ibanez",
       "Gimenez", "Ferrer", "Saez", "Pascual", "Vicente", "Hidalgo", "Mendez"]
_ni = 0

def _login(first, sur):
    base = f"{first.lower()}.{sur[0].lower()}"
    if base not in _used:
        return base
    base2 = f"{first.lower()}.{sur[:2].lower()}"
    if base2 not in _used:
        return base2
    i = 2
    while f"{base}{i}" in _used:
        i += 1
    return f"{base}{i}"

def add_user(login, first, surname, dept_ou, dept_groups, password,
             description="-", spns=None, extra=None):
    entry = {"firstname": first, "surname": surname, "password": password,
             "city": "Villalon de Campos", "description": description,
             "groups": list(dept_groups), "path": ou_path(dept_ou)}
    if spns:
        entry["spns"] = spns
    if extra:
        entry.update(entry.pop("__none__", {}) or {}); entry.update(extra)
    users[login] = entry
    _used.add(login)
    return login

def add_team(n, dept_ou, dept_groups, year=2020, desc=None):
    """Add n filler employees to an OU + groups, return their logins."""
    global _ni
    out = []
    for _ in range(n):
        first = FIRST[_ni % len(FIRST)]
        sur = SUR[(_ni * 13 + 5) % len(SUR)]
        _ni += 1
        login = _login(first, sur)
        pwd = f"{first}{sur}{year + (_ni % 6)}"
        d = desc or (dept_groups[0] + " - empleado")
        add_user(login, first, sur, dept_ou, list(dept_groups), pwd, d)
        out.append(login)
    return out

# --- Tier 0 (Domain Admins) -------------------------------------------------
add_user("carlos.f", "Carlos", "Fernandez", "Management",
         ["Management Board", "Tier0 Admins", "Domain Admins"],
         "QuesoManchego1975",
         "Fundador y CEO - cuenta historica con privilegios de dominio")
add_user("admin.t0", "Alberto", "Tejedor", "Tier0",
         ["Tier0 Admins", "Domain Admins"], "T0-P4ssw0rd-Adm!n",
         "Administrador de dominio (IT)")

# ===========================================================================
# CHAIN A  -  HR team (5) -> gMSA -> password resets -> Helpdesk -> DA
# ===========================================================================
# The whole "HR Payroll Admins" team (5 people) can read the payroll gMSA.
hr_payroll = []
hr_payroll.append(add_user("lucia.g", "Lucia", "Garcia", "HR",
    ["HR Department", "HR Payroll Admins"], "Lucia2021",
    "Responsable de nominas (AS-REP roastable)"))
hr_payroll.append(add_user("marta.b", "Marta", "Blanco", "HR",
    ["HR Department", "HR Payroll Admins"], "Marta2020",
    "Tecnico de nominas (AS-REP roastable)"))
hr_payroll += add_team(3, "HR", ["HR Department", "HR Payroll Admins"], 2019,
                       "Tecnico de nominas")
# normal HR user the gMSA can reset
add_user("diego.m", "Diego", "Moreno", "HR", ["HR Department"],
         "Diego.Moreno.88", "Auxiliar de RRHH")
# helpdesk admin that diego.m can reset; can add self to Domain Admins
add_user("sergio.h", "Sergio", "Herrero", "IT",
         ["IT Support", "Helpdesk Operators"], "H3lpd3sk!2023",
         "Administrador de soporte (helpdesk)")
add_team(4, "HR", ["HR Department"], 2018)  # extra HR staff (no path)

# ===========================================================================
# CHAIN B  -  ERP kerberoast -> DBAs -> Backup Team -> Server Admins -> DA
# ===========================================================================
add_user("svc_erp", "Service", "ERP", "ServiceAccounts",
         ["Service Accounts", "Database Administrators"], "Erp$vc_2019",
         "Cuenta de servicio del ERP (SAP legacy)",
         spns=["HTTP/erp.redil.local", "HTTP/erp"])
add_team(2, "IT", ["IT Support", "Database Administrators"], 2020,
         "Administrador de bases de datos")
add_user("raul.b", "Raul", "Benitez", "IT", ["IT Support"],
         "Raul.Benitez.2020", "Tecnico de sistemas (junior)")
add_team(2, "IT", ["IT Support", "Server Administrators"], 2021,
         "Administrador de servidores")

# ===========================================================================
# CHAIN C  -  Sales team (8) -> Purchasing -> PKI -> ADCS ESC4 (scoped) -> DA
# ===========================================================================
add_user("noelia.s", "Noelia", "Sanz", "Sales", ["Sales Department"],
         "Noelia2022", "Comercial de zona norte (AS-REP roastable)")
add_user("emilio.c", "Emilio", "Cortes", "Sales", ["Sales Department"],
         "Emilio2021", "Comercial de exportacion (AS-REP roastable)")
add_team(6, "Sales", ["Sales Department"], 2019, "Comercial")
add_user("pablo.c", "Pablo", "Castro", "Purchasing", ["Purchasing Department"],
         "Pablo.Castro.91", "Responsable de compras")
add_team(3, "Purchasing", ["Purchasing Department"], 2020, "Tecnico de compras")
add_user("hugo.p", "Hugo", "Prieto", "IT", ["IT Support", "PKI Administrators"],
         "PkiAdm!n_2023", "Administrador de la PKI interna")
add_team(1, "IT", ["IT Support", "PKI Administrators"], 2022,
         "Administrador de la PKI interna")

# ===========================================================================
# CHAIN D  -  Production (15) -> Maintenance Engineers (4) -> SCADA -> GPO -> DA
# ===========================================================================
prod_ops = add_team(15, "Production", ["Production Operators"], 2018,
                    "Operario de produccion (linea de curado)")
maint_eng = add_team(4, "Maintenance", ["Maintenance Engineers"], 2019,
                     "Ingeniero de mantenimiento industrial")
add_user("ivan.o", "Ivan", "Ortega", "Maintenance", ["OT SCADA Admins"],
         "Sc4da_Maint#21", "Ingeniero SCADA / OT (cuenta privilegiada)")
add_team(2, "IT", ["GPO Managers", "IT Support"], 2021,
         "Gestor de politicas de grupo (GPO)")

# ===========================================================================
# CHAIN E  -  Finance team (6) -> backup.svc -> [merges into Backup Team] -> B
# ===========================================================================
add_user("marcos.v", "Marcos", "Vega", "Finance", ["Finance Department"],
         "Marcos2020", "Contable senior (cuenta antigua, sin preautenticacion)")
add_team(5, "Finance", ["Finance Department"], 2019, "Contable")
add_user("backup.svc", "Service", "Backup", "ServiceAccounts",
         ["Service Accounts", "Backup Team"], "B4ckup$vc!",
         "Cuenta de servicio de copias (Veeam) - miembro de Backup Team")
add_team(1, "IT", ["IT Support", "Backup Team"], 2020,
         "Operador de copias de seguridad")

# --- other service accounts (kerberoastable) & departments (no path) -------
add_user("svc_sql", "Service", "SQL", "ServiceAccounts", ["Service Accounts"],
         "Sql$vc-2018", "Cuenta de servicio MSSQL (reporting)",
         spns=["MSSQLSvc/sql.redil.local:1433", "MSSQLSvc/sql.redil.local"])
add_user("svc_web", "Service", "Web", "ServiceAccounts", ["Service Accounts"],
         "W3b$vc_2020", "Cuenta de servicio del portal de pedidos",
         spns=["HTTP/pedidos.redil.local"])
add_team(8, "Warehouse", ["Warehouse Staff"], 2018, "Operario de almacen")
add_team(5, "Quality", ["Quality Lab"], 2019, "Tecnico de laboratorio/calidad")
add_team(4, "Marketing", ["Marketing Team"], 2020, "Tecnico de marketing")
add_team(2, "Management", ["Management Board"], 2017, "Direccion")

# ===========================================================================
# MULTI-PATH IT ADMINS  -  legacy permission accumulation.
# Over the years these admins were added to several privileged groups / given
# several ACEs "to get something done", and it was never cleaned up. Each ends up
# with MULTIPLE independent paths to Domain Admins (what GrexID flags as users
# with several escalation routes). They live in a 4th-level OU (Admin/IT/Administration).
# ===========================================================================
# raquel.dsi : in 3 privileged groups at once (B via DBAs, B via Backup Team,
#              D-tail via GPO Managers)
add_user("raquel.dsi", "Raquel", "Dominguez", "ITAdmin",
         ["Database Administrators", "Backup Team", "GPO Managers"],
         "Rd0m1nguez!Dsi", "Administradora de sistemas senior (permisos acumulados desde 2015)")
# nacho.dsi : Server Administrators (direct) + PKI Administrators (ESC4)
add_user("nacho.dsi", "Ignacio", "Duran", "ITAdmin",
         ["Server Administrators", "PKI Administrators"],
         "N4cho_Infra#21", "Administrador de infraestructura y PKI")
# sonia.legacy : no privileged group membership, but three legacy ACEs (below)
add_user("sonia.legacy", "Sonia", "Vela", "ITAdmin",
         ["IT Support"], "S0nia-L3gacy", "Cuenta tecnica heredada (ACLs directas acumuladas)")

# ===========================================================================
# REALISM POPULATION  -  accounts & groups WITHOUT any path to Domain Admin.
# Reflects a real, well-intentioned but not-very-mature company: department OUs
# exist, service/shared/contractor/disabled accounts are separated, role and
# resource groups are used - but structure is a bit inconsistent (some groups in
# a central "Groups" OU, some still in department OUs).
# Goal: keep users with a DA path at ~20-30% of the company.
# ===========================================================================
# --- benign groups (role + resource + distribution), all in OU=Groups -------
BENIGN_GROUPS = [
    # department sub-role groups (people, no escalation ACE)
    "Production Line Workers", "Production Shift Leaders", "Logistics & Transport",
    "Quality Auditors", "Customer Service", "Sales Back Office",
    "Accounts Payable", "Accounts Receivable", "Maintenance Technicians",
    "Digital Marketing", "Service Desk L1", "IT Interns", "Facilities & Cleaning",
    "Reception", "R&D New Products", "External Contractors",
    # resource / access groups (membership only, used on apps/shares/VPN)
    "VPN Users", "Remote Access Users", "WiFi Corporate", "ERP Users",
    "CAD Software Users", "Fileshare Finance RW", "Fileshare Finance RO",
    "Fileshare Production RW", "Fileshare Quality RW", "SharePoint Contributors",
    "SharePoint Readers", "Office Printer Admins",
    # distribution / org-wide
    "All Staff", "All Managers", "Department Heads",
]
for _g in BENIGN_GROUPS:
    groups["global"][_g] = {"path": ou_path("Groups")}
# distribution / org-wide groups live under OU=Distribution,OU=Groups
for _dg in ["All Staff", "All Managers", "Department Heads"]:
    groups["global"][_dg]["path"] = DIST_OU

# --- path-less population across the company --------------------------------
add_team(40, "Production", ["Production Line Workers"], 2016, "Operario de linea (envasado/curado)")
add_team(5,  "Production", ["Production Shift Leaders"], 2017, "Jefe de turno de produccion")
add_team(12, "Warehouse",  ["Logistics & Transport"], 2018, "Logistica y transporte")
add_team(5,  "Quality",    ["Quality Auditors"], 2019, "Auditor de calidad / APPCC")
add_team(10, "Sales",      ["Customer Service"], 2019, "Atencion al cliente")
add_team(4,  "Sales",      ["Sales Back Office"], 2020, "Back office comercial")
add_team(4,  "Finance",    ["Accounts Payable"], 2019, "Cuentas a pagar")
add_team(3,  "Finance",    ["Accounts Receivable"], 2020, "Cuentas a cobrar")
add_team(6,  "Maintenance", ["Maintenance Technicians"], 2018, "Tecnico de mantenimiento")
add_team(3,  "Marketing",  ["Digital Marketing"], 2021, "Marketing digital")
add_team(4,  "IT",         ["Service Desk L1"], 2021, "Tecnico de soporte nivel 1")
add_team(2,  "IT",         ["IT Interns"], 2022, "Becario de IT")
add_team(4,  "Management", ["Facilities & Cleaning"], 2018, "Servicios generales")
add_team(2,  "Management", ["Reception"], 2019, "Recepcion")
add_team(5,  "Quality",    ["R&D New Products"], 2020, "I+D nuevos productos")
add_team(8,  "Contractors", ["External Contractors"], 2022, "Contratista externo (temporal)")

# --- shared / generic accounts (a real company always has these) -----------
add_user("svc_scanner", "Scanner", "MFP", "SharedAccounts", ["Service Accounts"],
         "Sc4nn3r-MFP!", "Cuenta de escaner / multifuncion (SMB)")
add_user("shared.info", "Buzon", "Info", "SharedAccounts", [],
         "Inf0-M@ilb0x", "Buzon compartido info@redil.local")
add_user("shared.pedidos", "Buzon", "Pedidos", "SharedAccounts", [],
         "P3d1d0s-M@il", "Buzon compartido pedidos@redil.local")
add_user("reception.pc", "PC", "Recepcion", "SharedAccounts", ["Reception"],
         "R3cepc10n-PC", "Cuenta compartida del PC de recepcion")

# --- disabled leaver accounts (disabled by scripts/attributes.ps1) ----------
leavers = add_team(5, "DisabledAccounts", [], 2015, "Baja - empleado que ya no trabaja aqui")

# --- membership mesh: benign role/resource/DL memberships (adds realism,
#     never escalation). Applied to every user based on their OU. ------------
def _ou_of(login):
    p = users[login]["path"]
    return p.split(",")[0].replace("OU=", "")

office_ous = {"Sales", "Finance", "HR", "Marketing", "Purchasing", "IT", "Management", "Tier0"}
for login, u in list(users.items()):
    ou = _ou_of(login)
    grps = u["groups"]
    if ou == "Disabled":
        continue
    if "All Staff" not in grps:
        grps.append("All Staff")
    if ou in office_ous:
        grps += ["ERP Users", "VPN Users", "WiFi Corporate"]
    if ou in {"Production", "Maintenance", "Warehouse", "Quality"}:
        grps.append("WiFi Corporate")
    if ou == "Finance":
        grps.append("Fileshare Finance RW")
    if ou in {"Production", "Maintenance"}:
        grps.append("Fileshare Production RW")
    if ou in {"Maintenance"}:
        grps.append("CAD Software Users")
    if ou == "Quality":
        grps.append("Fileshare Quality RW")
    # de-duplicate, keep order
    seen = set(); u["groups"] = [g for g in grps if not (g in seen or seen.add(g))]

# department heads / managers (well-intentioned RBAC) -> benign DL ownership
for _mgr in ["carlos.f", "admin.t0"]:
    users[_mgr]["groups"].append("All Managers")
    users[_mgr]["groups"].append("Department Heads")

# ---------------------------------------------------------------------------
# Weak / themed passwords (to exercise GrexID's dictionary generation & audit).
# NOT for everyone - just a subset. Two flavours:
#   * typical dictionary passwords (season+year, "Password123", keyboard walks)
#   * passwords derived from the local context: Palencia, Villalon de Campos,
#     Tierra de Campos and nearby monuments/heritage (the kind a good OSINT
#     dictionary generator should synthesise from the company's location).
# The generator should crack these; the rest keep name+year style passwords.
# ---------------------------------------------------------------------------
DICTIONARY_PWDS = [
    "Password123", "Password1", "Qwerty123", "Admin1234", "Bienvenido1",
    "Verano2024", "Invierno2024", "Primavera2024", "Empresa2024", "Redil2024",
    "Cambiame1", "Usuario2024",
]
REGIONAL_PWDS = [  # Palencia / Villalon de Campos / Tierra de Campos / heritage
    "Palencia2024", "Villalon2024", "TierraDeCampos", "CristoDelOtero",
    "RolloDeVillalon", "PataDeMula", "QuesoDeVillalon", "CanalDeCastilla",
    "Fromista2024", "ParedesDeNava", "Becerril2024", "Carrion2024",
    "LaOlmeda2024", "Ampudia2024", "Palomares1", "CalleMayor1", "CampoGotico",
]

# Explicit weak passwords on a few footholds, so cracking a roastable hash with
# the generated dictionary directly yields an entry into a chain.
EXPLICIT_WEAK = {
    "lucia.g": "Palencia2024",     # HR Payroll (AS-REP) -> Chain A
    "marta.b": "Villalon2024",     # HR Payroll (AS-REP) -> Chain A
    "noelia.s": "Verano2024",      # Sales (AS-REP)      -> Chain C
    "emilio.c": "PataDeMula",      # Sales (AS-REP)      -> Chain C
    "marcos.v": "Password123",     # Finance (AS-REP)    -> Chain E
    "svc_web":  "Empresa2024",     # weak service account (kerberoastable)
}
for _lg, _pw in EXPLICIT_WEAK.items():
    if _lg in users:
        users[_lg]["password"] = _pw

# Spread the remaining themed passwords across ordinary (path-less) staff.
_PRIV = {"Tier0 Admins", "Domain Admins", "Server Administrators",
         "Database Administrators", "Backup Team", "PKI Administrators",
         "GPO Managers", "Helpdesk Operators", "OT SCADA Admins",
         "HR Payroll Admins", "Sales Department", "Finance Department",
         "Production Operators", "Maintenance Engineers"}
_used_pw = set(EXPLICIT_WEAK.values())
_remaining = [p for p in (REGIONAL_PWDS + DICTIONARY_PWDS) if p not in _used_pw]
_pool = sorted(
    lg for lg, u in users.items()
    if not (set(u["groups"]) & _PRIV)
    and u["path"].split(",")[0] not in ("OU=ServiceAccounts", "OU=SharedAccounts",
                                         "OU=Disabled")
    and lg not in EXPLICIT_WEAK
)
if _pool:
    _step = max(1, len(_pool) // len(_remaining))
    for _i, _pw in enumerate(_remaining):
        users[_pool[(_i * _step) % len(_pool)]]["password"] = _pw

# ---------------------------------------------------------------------------
# gMSA (payroll). HR Payroll Admins is granted read via scripts/gmsa_readers.ps1
# ---------------------------------------------------------------------------
gmsa = {"gmsa_payroll": {"gMSA_Name": "gmsa_payroll",
                         "gMSA_FQDN": "gmsa_payroll.redil.local",
                         "gMSA_SPNs": ["HTTP/payroll.redil.local"],
                         "gMSA_HostNames": [DC_HOSTNAME]}}

# ---------------------------------------------------------------------------
# ACLs = the edges of the escalation paths
# ---------------------------------------------------------------------------
acls = {}
def ace(name, for_, to, right, inheritance="None"):
    acls[name] = {"for": for_, "to": to, "right": right, "inheritance": inheritance}

# Terminal "-> Domain Admins" edges (GOAD-style AdminSDHolder abuse).
# Direct GenericAll on the Domain Admins group gives an immediate edge; the
# adminsdholder vuln role also grants GenericAll on AdminSDHolder + forces SDProp,
# so these persist (SDProp re-applies them from the AdminSDHolder template).
ADMINSDH = f"CN=AdminSDHolder,CN=System,{BASE}"

# CHAIN A (ReadGMSAPassword edge set by scripts/gmsa_readers.ps1)
ace("A_gmsa_fcp_diego",       "gmsa_payroll$", "diego.m", "Ext-User-Force-Change-Password")
ace("A_diego_fcp_sergio",     "diego.m", "sergio.h", "Ext-User-Force-Change-Password")
ace("A_sergio_ga_da",         "sergio.h", "Domain Admins", "GenericAll")
ace("A_sergio_ga_asdh",       "sergio.h", ADMINSDH, "GenericAll")

# CHAIN B
ace("B_dba_gw_backup",        "Database Administrators", "Backup Team", "GenericWrite")
ace("B_backup_ga_raul",       "Backup Team", "raul.b", "GenericAll")
ace("B_raul_wd_serveradmins", "raul.b", "Server Administrators", "WriteDacl")
ace("B_serveradmins_ga_da",   "Server Administrators", "Domain Admins", "GenericAll")
ace("B_serveradmins_ga_asdh", "Server Administrators", ADMINSDH, "GenericAll")

# CHAIN C (ADCSESC4 edge set by scripts/esc4.ps1)
ace("C_sales_fcp_pablo",      "Sales Department", "pablo.c", "Ext-User-Force-Change-Password")
ace("C_pablo_gw_pki",         "pablo.c", "PKI Administrators", "GenericWrite")

# CHAIN D
ace("D_prod_gw_maint",        "Production Operators", "Maintenance Engineers", "GenericWrite")
ace("D_maint_fcp_ivan",       "Maintenance Engineers", "ivan.o", "Ext-User-Force-Change-Password")
ace("D_ivan_gw_scada",        "ivan.o", "OT SCADA Admins", "GenericWrite")
ace("D_scada_wo_gpo",         "OT SCADA Admins", "GPO Managers", "WriteOwner")
ace("D_gpo_ga_da",            "GPO Managers", "Domain Admins", "GenericAll")
ace("D_gpo_ga_asdh",          "GPO Managers", ADMINSDH, "GenericAll")

# CHAIN E : Finance team -> backup.svc, which is a member of Backup Team
#           => the path MERGES into CHAIN B at the "Backup Team" node.
ace("E_finance_fcp_backupsvc", "Finance Department", "backup.svc", "Ext-User-Force-Change-Password")

# --- ALTERNATIVE / CROSS-LINK routes (so many users have MULTIPLE paths to DA,
#     and chains interconnect - realistic legacy sprawl) ---------------------
# raul.b (Chain B mid) can also seize GPO Managers -> a 2nd way up from raul.b.
ace("X_raul_gw_gpo",          "raul.b", "GPO Managers", "GenericWrite")
# OT SCADA Admins (Chain D) can also seize Backup Team -> jump into Chain B.
ace("X_scada_ga_backup",      "OT SCADA Admins", "Backup Team", "GenericAll")
# PKI Administrators (Chain C) can also seize GPO Managers -> 2nd route besides ESC4.
ace("X_pki_gw_gpo",           "PKI Administrators", "GPO Managers", "GenericWrite")

# --- sonia.legacy : three independent legacy ACEs (pure ACL accumulation) ----
ace("L_sonia_ga_backup",      "sonia.legacy", "Backup Team", "GenericAll")
ace("L_sonia_gw_pki",         "sonia.legacy", "PKI Administrators", "GenericWrite")
ace("L_sonia_fcp_sergio",     "sonia.legacy", "sergio.h", "Ext-User-Force-Change-Password")

# --- BENIGN, NON-ESCALATING ACLs (roles with real permissions over objects,
#     but every target is path-less, so they add NO route to Domain Admin) ---
# Service Desk L1 can reset passwords of warehouse staff (operational only).
ace("bg_servicedesk_fcp_warehouse", "Service Desk L1",
    ou_path("Warehouse"), "Ext-User-Force-Change-Password", "All")
# "All Managers" owns/manages the "All Staff" distribution list (add/remove).
ace("bg_managers_ga_allstaff", "All Managers", "All Staff", "GenericAll")
# Department Heads can read (only) the Sales OU (reporting visibility).
ace("bg_depthead_read_sales", "Department Heads", ou_path("Sales"),
    "ReadProperty", "All")
# HR Department can read staff objects in Marketing OU (benign HR visibility).
ace("bg_hr_read_marketing", "HR Department", ou_path("Marketing"),
    "ReadProperty", "All")

# ---------------------------------------------------------------------------
config = {
    "lab": {
        "hosts": {
            "dc01": {
                "hostname": DC_HOSTNAME, "type": "dc",
                "local_admin_password": DOMAIN_PASSWORD, "domain": DOMAIN,
                "path": BASE,
                "scripts": ["attributes.ps1", "gmsa_readers.ps1"],
                "vulns": ["disable_firewall", "adcs_esc4", "adminsdholder"],
                "vulns_vars": {
                    "adcs_esc4": {
                        # CHAIN C : scoped ESC4 (PKI Administrators only, not
                        # Domain Users). Runs as domain admin via the role.
                        "esc4": {
                            "adcs_esc4_group": "PKI Administrators",
                            "adcs_esc4_template": "User",
                        }
                    },
                    # Terminal DA edges via AdminSDHolder abuse (GOAD-style).
                    # The role grants each principal GenericAll on AdminSDHolder
                    # and forces SDProp, which COPIES that ACE onto Domain Admins
                    # (and every protected group) durably -> real GenericAll edge
                    # to Domain Admins. This is what makes the direct
                    # "GenericAll -> Domain Admins" ACEs below persist instead of
                    # being reverted by SDProp.
                    "adminsdholder": {
                        "sergio":       {"principal": "sergio.h"},              # Chain A
                        "serveradmins": {"principal": "Server Administrators"}, # Chains B + E
                        "gpomanagers":  {"principal": "GPO Managers"},          # Chain D
                    },
                },
            }
        },
        "domains": {
            DOMAIN: {
                "dc": "dc01", "domain_password": DOMAIN_PASSWORD,
                "netbios_name": NETBIOS, "ca_server": "dc01",
                "ca_web_enrollment": False, "trust": "",
                "laps_path": ou_path("Servers"),
                "organisation_units": organisation_units, "groups": groups,
                "multi_domain_groups_member": [], "gmsa": gmsa,
                "acls": acls, "users": users,
            }
        },
    }
}

# ---------------------------------------------------------------------------
# REDIL3 variant : the full REDIL identity set (same ~213 identities, the 5
# escalation paths, gMSA, scoped ADCS ESC4, AdminSDHolder terminals, nested OU
# tree, weak-password test set) PLUS an expanded machine fleet, so the lab can
# be used to generate and test LOGIN EVENTS across a realistic, tiered estate.
#
# Extra machines (all redil.local):
#   * dc01  (REDIL3DC01)  - domain controller (+ Enterprise CA)   .10
#   * srv01 (REDIL3SRV01) - member server, Server Admins = local admin   .21
#   * srv02 (REDIL3SRV02) - TIER 0 member server (NOT a DC), in OU=Tier0  .22
#   * ws01  (REDIL3WS01)  - workstation, All Staff may log on            .23
#   * ws02  (REDIL3WS02)  - workstation                                  .24
#   * lx01  (REDIL3LX01)  - Linux work machine, domain-enrolled via LDAP .25
#
# Distinct VM/host names (REDIL3*) so REDIL / REDIL2 / REDIL3 can coexist in the
# same hypervisor without a name clash. No log-collection platform is baked in;
# the hosts simply produce the logon surface (interactive / network / Kerberos)
# across the Tier 0 / Tier 1 / Tier 2 boundary.
# ---------------------------------------------------------------------------
DC3_HOSTNAME = "REDIL3DC01"

# Tier 1 - ordinary member server (same role as the REDIL2 member server).
SRV01 = {
    "hostname": "REDIL3SRV01",
    "type": "server",
    "local_admin_password": "Srv01-L0cal-Adm1n",
    "domain": DOMAIN,
    "path": ou_dn("REDIL", "Admin", "Servers"),
    "use_laps": False,
    "local_groups": {
        # Server admins are local admins on servers (realistic) -> AdminTo edge.
        "Administrators": [f"{NETBIOS}\\Server Administrators"],
        # Helpdesk can RDP to the member server -> CanRDP edge + RDP logons.
        "Remote Desktop Users": [f"{NETBIOS}\\IT Support"],
    },
    "scripts": [],
    "vulns": ["disable_firewall"],
}

# TIER 0 member server (NOT a domain controller). Its computer object lives in
# OU=Tier0,OU=Admin,OU=REDIL, which "tags" it Tier 0; only Tier 0 Admins may log
# on, giving a clean Tier 0 logon signal that is not the DC itself.
SRV02_TIER0 = {
    "hostname": "REDIL3SRV02",
    "type": "server",
    "local_admin_password": "Srv02-T0-L0cal-Adm1n",
    "domain": DOMAIN,
    "path": ou_dn("REDIL", "Admin", "Tier0"),
    "use_laps": False,
    "local_groups": {
        # Only Tier 0 admins administer / log on to the Tier 0 asset.
        "Administrators": [f"{NETBIOS}\\Tier0 Admins"],
        "Remote Desktop Users": [f"{NETBIOS}\\Tier0 Admins"],
    },
    "scripts": [],
    "vulns": ["disable_firewall"],
}

# Tier 2 - user endpoints. All Staff may log on interactively so ordinary users
# generate console / RDP logon events; IT Support are local admins.
def _workstation(hostname, pwd):
    return {
        "hostname": hostname,
        "type": "workstation",
        "local_admin_password": pwd,
        "domain": DOMAIN,
        "path": ou_dn("REDIL", "Workstations"),
        "use_laps": False,
        "local_groups": {
            "Administrators": [f"{NETBIOS}\\IT Support"],
            "Remote Desktop Users": [f"{NETBIOS}\\All Staff"],
        },
        "scripts": [],
        "vulns": ["disable_firewall"],
    }

WS01 = _workstation("REDIL3WS01", "Ws01-L0cal-Adm1n")
WS02 = _workstation("REDIL3WS02", "Ws02-L0cal-Adm1n")

# Linux work machine, enrolled to redil.local (realm/SSSD, LDAP auth). Domain
# users may SSH in; admins get sudo. Produces Linux PAM/SSSD login events backed
# by the same directory identities.
#
# IMPORTANT: the sudoers / realm-permit entries are written verbatim as
# "%<group>" and "realm permit -g <group>", so the group names must contain NO
# spaces and NO "DOMAIN\" prefix (visudo and the shell would choke). We therefore
# use two dedicated space-free groups, LinuxAdmins / LinuxUsers (same convention
# as the DRACARYS lab), nesting the real groups inside them.
LX01 = {
    "hostname": "REDIL3LX01",
    "type": "server",
    "os": "linux",
    "local_admin_password": "Lx01-L0cal-R00t!",
    "domain": DOMAIN,
    "path": BASE,
    "local_groups": {
        "sudoers": ["LinuxAdmins"],
        "ssh": ["LinuxUsers"],
    },
    "scripts": [],
}

if __name__ == "__main__":
    import copy
    config3 = copy.deepcopy(config)
    dom = config3["lab"]["domains"][DOMAIN]

    # distinct DC name so the three REDIL labs can coexist in one hypervisor
    config3["lab"]["hosts"]["dc01"]["hostname"] = DC3_HOSTNAME
    # the gMSA host entry must follow the renamed DC
    for _g in dom["gmsa"].values():
        _g["gMSA_HostNames"] = [DC3_HOSTNAME]
    # dedicated OU for the two workstations (OU=Tier0 already exists for srv02)
    dom["organisation_units"]["Workstations"] = {"path": ou_dn("REDIL")}

    # space-free linux access groups (sudo / ssh on lx01). They nest the real
    # groups so IT Support get sudo and All Staff can log on, while the names
    # that land in /etc/sudoers and `realm permit -g` stay single-token.
    dom["groups"]["global"]["LinuxAdmins"] = {
        "path": ou_path("Groups"), "members": ["IT Support"]}
    dom["groups"]["global"]["LinuxUsers"] = {
        "path": ou_path("Groups"), "members": ["All Staff"]}

    # add the expanded fleet
    config3["lab"]["hosts"]["srv01"] = SRV01
    config3["lab"]["hosts"]["srv02"] = SRV02_TIER0
    config3["lab"]["hosts"]["ws01"] = WS01
    config3["lab"]["hosts"]["ws02"] = WS02
    config3["lab"]["hosts"]["lx01"] = LX01

    with open("/home/user/GOAD_EE/ad/REDIL3/data/config.json", "w",
              encoding="utf-8") as f:
        json.dump(config3, f, indent=4, ensure_ascii=False)
    print("REDIL3 -> users:", len(users), "groups:", len(groups["global"]),
          "ous:", len(dom["organisation_units"]), "acls:", len(acls),
          "hosts:", len(config3["lab"]["hosts"]),
          "(", ", ".join(h["hostname"] for h in config3["lab"]["hosts"].values()), ")")
