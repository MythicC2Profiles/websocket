from mythic_container.C2ProfileBase import *
import pathlib



class Websocket(C2Profile):
    name = "websocket"
    description = f"Websocket C2 Server with Poll and Push capabilities."
    author = "@xorrior"
    is_p2p = False
    semver = "0.2.0"
    agent_icon_path = pathlib.Path(".") / "websocket" / "mythic" / "websocket.svg"
    dark_mode_agent_icon_path = pathlib.Path(".") / "websocket" / "mythic" / "websocket_darkmode.svg"
    server_binary_path = pathlib.Path(".") / "websocket" / "c2_code" / "mythic_websocket_server"
    server_folder_path = pathlib.Path(".") / "websocket" / "c2_code"
    parameters = [
        C2ProfileParameter(
            name="callback_host",
            description="Callback Host",
            default_value="ws://127.0.0.1",
            verifier_regex="^(ws|wss)://[a-zA-Z0-9]+",
            ui_position=1,
        ),
        C2ProfileParameter(
            name="callback_port",
            description="Callback Port",
            default_value="8081",
            verifier_regex="^[0-9]+$",
            required=True,
            ui_position=2,
        ),
        C2ProfileParameter(
            name="USER_AGENT",
            description="User Agent",
            default_value="Mozilla/5.0 (Windows NT 6.3; Trident/7.0; rv:11.0) like Gecko",
            required=False,
            ui_position=3,
        ),
        C2ProfileParameter(
            name="AESPSK",
            description="Crypto type",
            default_value="aes256_hmac",
            parameter_type=ParameterType.ChooseOne,
            choices=["aes256_hmac", "none"],
            required=False,
            crypto_type=True,
            ui_position=4,
        ),
        C2ProfileParameter(
            name="callback_interval",
            description="Callback Interval in seconds",
            default_value="10",
            verifier_regex="^[0-9]+$",
            required=False,
            ui_position=5,
        ),
        C2ProfileParameter(
            name="callback_jitter",
            description="Callback Jitter in percent",
            default_value="37",
            verifier_regex="^[0-9]+$",
            required=False,
            ui_position=6,
        ),
        C2ProfileParameter(
            name="encrypted_exchange_check",
            description="Perform Key Exchange",
            choices=["T", "F"],
            parameter_type=ParameterType.ChooseOne,
            required=False,
            ui_position=7,
        ),
        C2ProfileParameter(
            name="domain_front",
            description="Host header value for domain fronting",
            default_value="",
            required=False,
            ui_position=8,
        ),
        C2ProfileParameter(
            name="ENDPOINT_REPLACE",
            description="Websockets Endpoint",
            default_value="socket",
            required=False,
            ui_position=9,
        ),
        C2ProfileParameter(
            name="tasking_type",
            description="'Poll' for tasking at an interval or have Mythic 'Push' new tasking as it arrives",
            default_value="Poll",
            choices=["Poll", "Push"],
            parameter_type=ParameterType.ChooseOne,
            ui_position=10,
            required=False,
        ),
        C2ProfileParameter(
            name="killdate",
            description="Killdate for when the C2 Profile should stop working and exit the agent",
            default_value=180,
            parameter_type=ParameterType.Date,
            ui_position=11,
            required=False,
        ),
        C2ProfileParameter(
            name="proxy_host",
            description="Manual proxy host to use for connection in https://domain:port format",
            default_value="",
            parameter_type=ParameterType.String,
            ui_position=12,
            required=False,
        ),
        C2ProfileParameter(
            name="proxy_user",
            description="Username to use for auth to proxy_host if needed",
            default_value="",
            parameter_type=ParameterType.String,
            ui_position=13,
            required=False,
        ),
        C2ProfileParameter(
            name="proxy_pass",
            description="Password to use for auth to proxy_host if needed",
            default_value="",
            parameter_type=ParameterType.String,
            ui_position=14,
            required=False,
        ),
    ]

    async def redirect_rules(self, inputMsg: C2GetRedirectorRulesMessage) -> C2GetRedirectorRulesMessageResponse:
        """Generate Apache ModRewrite rules given the Payload's C2 configuration

        :param inputMsg: Payload's C2 Profile configuration
        :return: C2GetRedirectorRulesMessageResponse detailing some Apache ModRewrite rules for the payload
        """
        response = C2GetRedirectorRulesMessageResponse(Success=True)
        output = "########################################\n"
        output += "# You need to enable the appropriate proxy mod in apache for websocket proxying to work:\n"
        output += "# `sudo a2enmod proxy_wstunnel`"
        output += "## .htaccess START\n"
        output += "RewriteEngine On\n"
        with open("websocket/c2_code/config.json", "r") as f:
            config = json.load(f)
            for i in range(len(config["instances"])):
                url = "\"wss://" if config["instances"][i]["usessl"] else "\"ws://"
                url += f"C2_SERVER_HERE:{config['instances'][i]['bindaddress'].split(':')[1]}"
                url += "%{REQUEST_URI}\" [P,L]"
                output += "RewriteCond %{REQUEST_METHOD} ^(GET|POST) [NC]\n"
                output += f"RewriteCond %{{REQUEST_URI}} ^(/{inputMsg.Parameters['ENDPOINT_REPLACE']}.*)$\n"
                userAgent = inputMsg.Parameters['USER_AGENT'].replace('(', '\\(').replace(')', '\\)')
                output += f"RewriteCond %{{HTTP_USER_AGENT}} \"{userAgent}\"\n"
                output += "RewriteCond %{HTTP:Upgrade} websocket [NC]\n"
                output += "RewriteCond %{HTTP:Connection} upgrade [NC]\n"
                output += f"RewriteRule ^.*$ {url}\n"

        output += "RewriteRule ^.*$ redirect/? [L,R=302]\n"
        output += "## .htaccess END\n"
        output += "########################################\n"
        response.Message = output
        return response

    async def host_file(self, inputMsg: C2HostFilesMessage) -> C2HostFilesMessageResponse:
        """Host a file through a c2 channel

        :param inputMsg: The file UUID to host and which URL to host it at
        :return: C2HostFileMessageResponse detailing success or failure to host the file
        """
        response = C2HostFilesMessageResponse(Success=False)
        try:
            config = json.load(open("websocket/c2_code/config.json", "r"))
            for i in range(len(config["instances"])):
                if "payloads" not in config["instances"][i]:
                    config["instances"][i]["payloads"] = {}
                for f in inputMsg.Files:
                    if f.Remove:
                        del config["instances"][i]["payloads"][f.HostURL]
                        continue
                    config["instances"][i]["payloads"][f.HostURL] = {
                        "agent_file_id": f.AgentFileID,
                        "download_token": f.DownloadToken,
                    }
            with open("websocket/c2_code/config.json", 'w') as configFile:
                configFile.write(json.dumps(config, indent=4))
            response.Success = True
            response.Message = "Successfully updated"
        except Exception as e:
            response.Error = f"{e}"
        return response
