"""Mock BMC 的記憶體資源樹（以 DMTF 公開 mockup 為藍本簡化）."""


def build_tree() -> dict:
    """回傳 {uri: resource_dict}；每次呼叫產生獨立可變副本."""
    t: dict[str, dict] = {}

    t["/redfish/v1"] = {
        "@odata.id": "/redfish/v1",
        "@odata.type": "#ServiceRoot.v1_11_0.ServiceRoot",
        "Id": "RootService",
        "Name": "Root Service",
        "RedfishVersion": "1.15.0",
        "UUID": "92384634-2938-2342-8820-489239905423",
        "Product": "Mock BMC Server",
        "Systems": {"@odata.id": "/redfish/v1/Systems"},
        "Chassis": {"@odata.id": "/redfish/v1/Chassis"},
        "Managers": {"@odata.id": "/redfish/v1/Managers"},
        "SessionService": {"@odata.id": "/redfish/v1/SessionService"},
        "AccountService": {"@odata.id": "/redfish/v1/AccountService"},
        "UpdateService": {"@odata.id": "/redfish/v1/UpdateService"},
        "EventService": {"@odata.id": "/redfish/v1/EventService"},
        "TaskService": {"@odata.id": "/redfish/v1/TaskService"},
        "CertificateService": {"@odata.id": "/redfish/v1/CertificateService"},
        "TelemetryService": {"@odata.id": "/redfish/v1/TelemetryService"},
        "Links": {"Sessions": {"@odata.id": "/redfish/v1/SessionService/Sessions"}},
    }

    # ---- Systems ----
    t["/redfish/v1/Systems"] = _collection(
        "/redfish/v1/Systems", "#ComputerSystemCollection.ComputerSystemCollection",
        "Computer System Collection", ["/redfish/v1/Systems/1"])
    t["/redfish/v1/Systems/1"] = {
        "@odata.id": "/redfish/v1/Systems/1",
        "@odata.type": "#ComputerSystem.v1_16_0.ComputerSystem",
        "Id": "1", "Name": "System One", "SystemType": "Physical",
        "Manufacturer": "Contoso", "Model": "MockServer 3000",
        "SerialNumber": "SN1234567890", "BiosVersion": "P89 v2.74",
        "PowerState": "On",
        "Status": {"State": "Enabled", "Health": "OK"},
        "ProcessorSummary": {"Count": 2, "Model": "Mock CPU"},
        "MemorySummary": {"TotalSystemMemoryGiB": 64},
        "Boot": {
            "BootSourceOverrideTarget": "None",
            "BootSourceOverrideEnabled": "Disabled",
            "BootSourceOverrideTarget@Redfish.AllowableValues":
                ["None", "Pxe", "Hdd", "Cd", "BiosSetup", "Usb"],
        },
        "Processors": {"@odata.id": "/redfish/v1/Systems/1/Processors"},
        "Memory": {"@odata.id": "/redfish/v1/Systems/1/Memory"},
        "Storage": {"@odata.id": "/redfish/v1/Systems/1/Storage"},
        "EthernetInterfaces":
            {"@odata.id": "/redfish/v1/Systems/1/EthernetInterfaces"},
        "Actions": {"#ComputerSystem.Reset": {
            "target": "/redfish/v1/Systems/1/Actions/ComputerSystem.Reset",
            "ResetType@Redfish.AllowableValues":
                ["On", "ForceOff", "GracefulShutdown", "GracefulRestart",
                 "ForceRestart"],
        }},
        "Links": {"Chassis": [{"@odata.id": "/redfish/v1/Chassis/1"}],
                  "ManagedBy": [{"@odata.id": "/redfish/v1/Managers/BMC"}]},
    }
    t["/redfish/v1/Systems/1/Processors"] = _collection(
        "/redfish/v1/Systems/1/Processors",
        "#ProcessorCollection.ProcessorCollection", "Processors",
        ["/redfish/v1/Systems/1/Processors/CPU1",
         "/redfish/v1/Systems/1/Processors/CPU2"])
    for n in ("1", "2"):
        t[f"/redfish/v1/Systems/1/Processors/CPU{n}"] = {
            "@odata.id": f"/redfish/v1/Systems/1/Processors/CPU{n}",
            "@odata.type": "#Processor.v1_12_0.Processor",
            "Id": f"CPU{n}", "Name": f"Processor {n}", "Socket": f"CPU {n}",
            "ProcessorType": "CPU", "TotalCores": 16, "TotalThreads": 32,
            "Status": {"State": "Enabled", "Health": "OK"},
        }
    t["/redfish/v1/Systems/1/Memory"] = _collection(
        "/redfish/v1/Systems/1/Memory", "#MemoryCollection.MemoryCollection",
        "Memory", ["/redfish/v1/Systems/1/Memory/DIMM1",
                   "/redfish/v1/Systems/1/Memory/DIMM2"])
    for n in ("1", "2"):
        t[f"/redfish/v1/Systems/1/Memory/DIMM{n}"] = {
            "@odata.id": f"/redfish/v1/Systems/1/Memory/DIMM{n}",
            "@odata.type": "#Memory.v1_14_0.Memory",
            "Id": f"DIMM{n}", "Name": f"DIMM {n}", "CapacityMiB": 32768,
            "MemoryDeviceType": "DDR4",
            "Status": {"State": "Enabled", "Health": "OK"},
        }
    t["/redfish/v1/Systems/1/Storage"] = _collection(
        "/redfish/v1/Systems/1/Storage", "#StorageCollection.StorageCollection",
        "Storage", ["/redfish/v1/Systems/1/Storage/1"])
    t["/redfish/v1/Systems/1/Storage/1"] = {
        "@odata.id": "/redfish/v1/Systems/1/Storage/1",
        "@odata.type": "#Storage.v1_10_0.Storage",
        "Id": "1", "Name": "Local Storage Controller",
        "Status": {"State": "Enabled", "Health": "OK"},
        "Drives": [{"@odata.id": "/redfish/v1/Systems/1/Storage/1/Drives/0"}],
    }
    t["/redfish/v1/Systems/1/Storage/1/Drives/0"] = {
        "@odata.id": "/redfish/v1/Systems/1/Storage/1/Drives/0",
        "@odata.type": "#Drive.v1_12_0.Drive",
        "Id": "0", "Name": "Drive 0", "CapacityBytes": 960197124096,
        "MediaType": "SSD", "Protocol": "SATA",
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/Systems/1/EthernetInterfaces"] = _collection(
        "/redfish/v1/Systems/1/EthernetInterfaces",
        "#EthernetInterfaceCollection.EthernetInterfaceCollection",
        "Ethernet Interfaces",
        ["/redfish/v1/Systems/1/EthernetInterfaces/NIC1"])
    t["/redfish/v1/Systems/1/EthernetInterfaces/NIC1"] = {
        "@odata.id": "/redfish/v1/Systems/1/EthernetInterfaces/NIC1",
        "@odata.type": "#EthernetInterface.v1_8_0.EthernetInterface",
        "Id": "NIC1", "Name": "Ethernet Interface 1",
        "MACAddress": "AA:BB:CC:DD:EE:01",
        "Status": {"State": "Enabled", "Health": "OK"},
    }

    # ---- Chassis ----
    t["/redfish/v1/Chassis"] = _collection(
        "/redfish/v1/Chassis", "#ChassisCollection.ChassisCollection",
        "Chassis Collection", ["/redfish/v1/Chassis/1"])
    t["/redfish/v1/Chassis/1"] = {
        "@odata.id": "/redfish/v1/Chassis/1",
        "@odata.type": "#Chassis.v1_19_0.Chassis",
        "Id": "1", "Name": "Computer System Chassis", "ChassisType": "RackMount",
        "Manufacturer": "Contoso", "SerialNumber": "CH-998877",
        "Status": {"State": "Enabled", "Health": "OK"},
        "Thermal": {"@odata.id": "/redfish/v1/Chassis/1/Thermal"},
        "Power": {"@odata.id": "/redfish/v1/Chassis/1/Power"},
        "Links": {"ComputerSystems": [{"@odata.id": "/redfish/v1/Systems/1"}],
                  "ManagedBy": [{"@odata.id": "/redfish/v1/Managers/BMC"}]},
    }
    t["/redfish/v1/Chassis/1/Thermal"] = {
        "@odata.id": "/redfish/v1/Chassis/1/Thermal",
        "@odata.type": "#Thermal.v1_7_0.Thermal",
        "Id": "Thermal", "Name": "Thermal",
        "Temperatures": [
            {"MemberId": "0", "Name": "CPU1 Temp", "ReadingCelsius": 41,
             "UpperThresholdCritical": 95, "LowerThresholdCritical": 0,
             "Status": {"State": "Enabled", "Health": "OK"}},
            {"MemberId": "1", "Name": "Inlet Temp", "ReadingCelsius": 24,
             "UpperThresholdCritical": 55,
             "Status": {"State": "Enabled", "Health": "OK"}},
        ],
        "Fans": [
            {"MemberId": "0", "Name": "Fan 1", "Reading": 5200,
             "ReadingUnits": "RPM", "Status": {"State": "Enabled", "Health": "OK"}},
            {"MemberId": "1", "Name": "Fan 2", "Reading": 5150,
             "ReadingUnits": "RPM", "Status": {"State": "Enabled", "Health": "OK"}},
        ],
    }
    t["/redfish/v1/Chassis/1/Power"] = {
        "@odata.id": "/redfish/v1/Chassis/1/Power",
        "@odata.type": "#Power.v1_7_0.Power",
        "Id": "Power", "Name": "Power",
        "PowerControl": [{"MemberId": "0", "Name": "System Power Control",
                          "PowerConsumedWatts": 344}],
        "PowerSupplies": [
            {"MemberId": "0", "Name": "PSU 1",
             "Status": {"State": "Enabled", "Health": "OK"}},
            {"MemberId": "1", "Name": "PSU 2",
             "Status": {"State": "Enabled", "Health": "OK"}},
        ],
        "Voltages": [
            {"MemberId": "0", "Name": "VRM1 Voltage", "ReadingVolts": 12.1,
             "UpperThresholdCritical": 13.0, "LowerThresholdCritical": 11.0,
             "Status": {"State": "Enabled", "Health": "OK"}},
        ],
    }

    # ---- Managers ----
    t["/redfish/v1/Managers"] = _collection(
        "/redfish/v1/Managers", "#ManagerCollection.ManagerCollection",
        "Manager Collection", ["/redfish/v1/Managers/BMC"])
    t["/redfish/v1/Managers/BMC"] = {
        "@odata.id": "/redfish/v1/Managers/BMC",
        "@odata.type": "#Manager.v1_13_0.Manager",
        "Id": "BMC", "Name": "Manager", "ManagerType": "BMC",
        "FirmwareVersion": "2.45.455b66-rev1",
        "DateTime": "2026-06-12T10:35:16+08:00",
        "DateTimeLocalOffset": "+08:00",
        "Status": {"State": "Enabled", "Health": "OK"},
        "SerialConsole": {"ServiceEnabled": True, "MaxConcurrentSessions": 1},
        "GraphicalConsole": {"ServiceEnabled": True, "MaxConcurrentSessions": 2},
        "NetworkProtocol":
            {"@odata.id": "/redfish/v1/Managers/BMC/NetworkProtocol"},
        "EthernetInterfaces":
            {"@odata.id": "/redfish/v1/Managers/BMC/EthernetInterfaces"},
        "LogServices": {"@odata.id": "/redfish/v1/Managers/BMC/LogServices"},
        "VirtualMedia": {"@odata.id": "/redfish/v1/Managers/BMC/VirtualMedia"},
        "Actions": {"#Manager.Reset": {
            "target": "/redfish/v1/Managers/BMC/Actions/Manager.Reset",
            "ResetType@Redfish.AllowableValues":
                ["GracefulRestart", "ForceRestart"],
        }},
        "Links": {"ManagerForServers": [{"@odata.id": "/redfish/v1/Systems/1"}]},
    }
    t["/redfish/v1/Managers/BMC/NetworkProtocol"] = {
        "@odata.id": "/redfish/v1/Managers/BMC/NetworkProtocol",
        "@odata.type": "#ManagerNetworkProtocol.v1_9_0.ManagerNetworkProtocol",
        "Id": "NetworkProtocol", "Name": "Manager Network Protocol",
        "HostName": "mock-bmc",
        "HTTP": {"ProtocolEnabled": False, "Port": 80},
        "HTTPS": {"ProtocolEnabled": True, "Port": 443},
        "SSH": {"ProtocolEnabled": True, "Port": 22},
        "IPMI": {"ProtocolEnabled": False, "Port": 623},
        "NTP": {"ProtocolEnabled": True, "Port": 123},
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/Managers/BMC/EthernetInterfaces"] = _collection(
        "/redfish/v1/Managers/BMC/EthernetInterfaces",
        "#EthernetInterfaceCollection.EthernetInterfaceCollection",
        "Manager Ethernet Interfaces",
        ["/redfish/v1/Managers/BMC/EthernetInterfaces/1"])
    t["/redfish/v1/Managers/BMC/EthernetInterfaces/1"] = {
        "@odata.id": "/redfish/v1/Managers/BMC/EthernetInterfaces/1",
        "@odata.type": "#EthernetInterface.v1_8_0.EthernetInterface",
        "Id": "1", "Name": "Manager NIC",
        "MACAddress": "AA:BB:CC:DD:EE:FF",
        "IPv4Addresses": [{"Address": "192.168.1.100",
                           "SubnetMask": "255.255.255.0",
                           "Gateway": "192.168.1.1",
                           "AddressOrigin": "Static"}],
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/Managers/BMC/LogServices"] = _collection(
        "/redfish/v1/Managers/BMC/LogServices",
        "#LogServiceCollection.LogServiceCollection", "Log Services",
        ["/redfish/v1/Managers/BMC/LogServices/SEL"])
    t["/redfish/v1/Managers/BMC/LogServices/SEL"] = {
        "@odata.id": "/redfish/v1/Managers/BMC/LogServices/SEL",
        "@odata.type": "#LogService.v1_3_0.LogService",
        "Id": "SEL", "Name": "System Event Log",
        "Status": {"State": "Enabled", "Health": "OK"},
        "Entries": {"@odata.id": "/redfish/v1/Managers/BMC/LogServices/SEL/Entries"},
    }
    t["/redfish/v1/Managers/BMC/LogServices/SEL/Entries"] = _collection(
        "/redfish/v1/Managers/BMC/LogServices/SEL/Entries",
        "#LogEntryCollection.LogEntryCollection", "SEL Entries",
        ["/redfish/v1/Managers/BMC/LogServices/SEL/Entries/1"])
    # collection 內嵌條目（多數 BMC 直接內嵌）
    t["/redfish/v1/Managers/BMC/LogServices/SEL/Entries"]["Members"] = [{
        "@odata.id": "/redfish/v1/Managers/BMC/LogServices/SEL/Entries/1",
        "@odata.type": "#LogEntry.v1_9_0.LogEntry",
        "Id": "1", "Name": "Log Entry 1", "Severity": "OK",
        "Created": "2026-06-10T08:00:00+08:00",
        "Message": "System boot completed",
        "EntryType": "SEL",
    }]
    t["/redfish/v1/Managers/BMC/LogServices/SEL/Entries/1"] = \
        t["/redfish/v1/Managers/BMC/LogServices/SEL/Entries"]["Members"][0]
    t["/redfish/v1/Managers/BMC/VirtualMedia"] = _collection(
        "/redfish/v1/Managers/BMC/VirtualMedia",
        "#VirtualMediaCollection.VirtualMediaCollection", "Virtual Media",
        ["/redfish/v1/Managers/BMC/VirtualMedia/CD1"])
    t["/redfish/v1/Managers/BMC/VirtualMedia/CD1"] = {
        "@odata.id": "/redfish/v1/Managers/BMC/VirtualMedia/CD1",
        "@odata.type": "#VirtualMedia.v1_5_0.VirtualMedia",
        "Id": "CD1", "Name": "Virtual CD",
        "MediaTypes": ["CD", "DVD"], "Inserted": False,
    }

    # ---- SessionService / AccountService ----
    t["/redfish/v1/SessionService"] = {
        "@odata.id": "/redfish/v1/SessionService",
        "@odata.type": "#SessionService.v1_1_8.SessionService",
        "Id": "SessionService", "Name": "Session Service",
        "ServiceEnabled": True, "SessionTimeout": 1800,
        "Sessions": {"@odata.id": "/redfish/v1/SessionService/Sessions"},
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/SessionService/Sessions"] = _collection(
        "/redfish/v1/SessionService/Sessions",
        "#SessionCollection.SessionCollection", "Sessions", [])
    t["/redfish/v1/AccountService"] = {
        "@odata.id": "/redfish/v1/AccountService",
        "@odata.type": "#AccountService.v1_10_0.AccountService",
        "Id": "AccountService", "Name": "Account Service",
        "ServiceEnabled": True, "MinPasswordLength": 8,
        "AccountLockoutThreshold": 5,
        "Accounts": {"@odata.id": "/redfish/v1/AccountService/Accounts"},
        "Roles": {"@odata.id": "/redfish/v1/AccountService/Roles"},
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/AccountService/Accounts"] = _collection(
        "/redfish/v1/AccountService/Accounts",
        "#ManagerAccountCollection.ManagerAccountCollection", "Accounts",
        ["/redfish/v1/AccountService/Accounts/1"])
    t["/redfish/v1/AccountService/Accounts/1"] = {
        "@odata.id": "/redfish/v1/AccountService/Accounts/1",
        "@odata.type": "#ManagerAccount.v1_8_0.ManagerAccount",
        "Id": "1", "Name": "User Account", "UserName": "admin",
        "RoleId": "Administrator", "Enabled": True, "Password": None,
    }
    t["/redfish/v1/AccountService/Roles"] = _collection(
        "/redfish/v1/AccountService/Roles",
        "#RoleCollection.RoleCollection", "Roles",
        [f"/redfish/v1/AccountService/Roles/{r}"
         for r in ("Administrator", "Operator", "ReadOnly")])
    for role in ("Administrator", "Operator", "ReadOnly"):
        t[f"/redfish/v1/AccountService/Roles/{role}"] = {
            "@odata.id": f"/redfish/v1/AccountService/Roles/{role}",
            "@odata.type": "#Role.v1_3_1.Role",
            "Id": role, "Name": f"{role} Role", "RoleId": role,
            "IsPredefined": True,
        }

    # ---- UpdateService ----
    t["/redfish/v1/UpdateService"] = {
        "@odata.id": "/redfish/v1/UpdateService",
        "@odata.type": "#UpdateService.v1_11_0.UpdateService",
        "Id": "UpdateService", "Name": "Update Service", "ServiceEnabled": True,
        "FirmwareInventory":
            {"@odata.id": "/redfish/v1/UpdateService/FirmwareInventory"},
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/UpdateService/FirmwareInventory"] = _collection(
        "/redfish/v1/UpdateService/FirmwareInventory",
        "#SoftwareInventoryCollection.SoftwareInventoryCollection",
        "Firmware Inventory",
        ["/redfish/v1/UpdateService/FirmwareInventory/BMC",
         "/redfish/v1/UpdateService/FirmwareInventory/BIOS"])
    t["/redfish/v1/UpdateService/FirmwareInventory/BMC"] = {
        "@odata.id": "/redfish/v1/UpdateService/FirmwareInventory/BMC",
        "@odata.type": "#SoftwareInventory.v1_5_0.SoftwareInventory",
        "Id": "BMC", "Name": "BMC Firmware", "Version": "2.45.455b66-rev1",
        "Updateable": True,
    }
    t["/redfish/v1/UpdateService/FirmwareInventory/BIOS"] = {
        "@odata.id": "/redfish/v1/UpdateService/FirmwareInventory/BIOS",
        "@odata.type": "#SoftwareInventory.v1_5_0.SoftwareInventory",
        "Id": "BIOS", "Name": "System BIOS", "Version": "P89 v2.74",
        "Updateable": True,
    }

    # ---- 其他服務 ----
    t["/redfish/v1/EventService"] = {
        "@odata.id": "/redfish/v1/EventService",
        "@odata.type": "#EventService.v1_7_0.EventService",
        "Id": "EventService", "Name": "Event Service", "ServiceEnabled": True,
        "EventTypesForSubscription": ["Alert", "StatusChange"],
        "Subscriptions":
            {"@odata.id": "/redfish/v1/EventService/Subscriptions"},
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/EventService/Subscriptions"] = _collection(
        "/redfish/v1/EventService/Subscriptions",
        "#EventDestinationCollection.EventDestinationCollection",
        "Event Subscriptions", [])
    t["/redfish/v1/TaskService"] = {
        "@odata.id": "/redfish/v1/TaskService",
        "@odata.type": "#TaskService.v1_2_0.TaskService",
        "Id": "TaskService", "Name": "Task Service", "ServiceEnabled": True,
        "Tasks": {"@odata.id": "/redfish/v1/TaskService/Tasks"},
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    t["/redfish/v1/TaskService/Tasks"] = _collection(
        "/redfish/v1/TaskService/Tasks", "#TaskCollection.TaskCollection",
        "Tasks", [])
    t["/redfish/v1/CertificateService"] = {
        "@odata.id": "/redfish/v1/CertificateService",
        "@odata.type": "#CertificateService.v1_0_4.CertificateService",
        "Id": "CertificateService", "Name": "Certificate Service",
    }
    t["/redfish/v1/TelemetryService"] = {
        "@odata.id": "/redfish/v1/TelemetryService",
        "@odata.type": "#TelemetryService.v1_3_1.TelemetryService",
        "Id": "TelemetryService", "Name": "Telemetry Service",
        "ServiceEnabled": True,
        "Status": {"State": "Enabled", "Health": "OK"},
    }
    return t


def _collection(uri: str, odata_type: str, name: str, members: list[str]) -> dict:
    return {
        "@odata.id": uri,
        "@odata.type": odata_type,
        "Name": name,
        "Members": [{"@odata.id": m} for m in members],
        "Members@odata.count": len(members),
    }
