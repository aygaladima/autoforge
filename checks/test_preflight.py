"""Negative controls for the offline owner installation check."""
import unittest
from unittest.mock import patch

from checks import preflight


class Preflight(unittest.TestCase):
    def profile(self):
        result = {name:dict(read_only=True, cap_drop=["ALL"], security_opt=["no-new-privileges:true"],
                           healthcheck={"test":["CMD","check"]}) for name in ("api","worker","edge")}
        for name, tag in preflight.IMAGES.items():
            result[name].update(image=tag,volumes=[dict(type="volume",source="state",target="/data")])
        result["api"].update(command=["python","app.py","private"],environment={"TRUST_EDGE":"1"},
                             secrets=[{"source":"mfa"}])
        result["worker"]["network_mode"]="none"
        result["edge"]["ports"]=[dict(host_ip="127.0.0.1",target=p,published=str(p)) for p in (8443,9443)]
        return result

    def test_configuration_drift(self):
        preflight.check_profile(self.profile())
        for name, change in (("worker",dict(network_mode="bridge")),("api",dict(ports=[8080])),
                             ("api",dict(command=["python","app.py","demo"])),
                             ("api",dict(environment={"TRUST_EDGE":"1","PAYSTACK_USD_TEST":"confirmed"})),
                             ("worker",dict(environment={"DB":"/data/other.db"})),
                             ("edge",dict(ports=[])),("edge",dict(privileged=True))):
            with self.subTest(service=name, change=change):
                services=self.profile()
                services[name].update(change)
                with self.assertRaises(ValueError):
                    preflight.check_profile(services)

    def test_mismatched_worker(self):
        image = [{"Id":"local", "Config":dict(User="10001", Env=["DB=/data/state.db"],
                                              Cmd=["python","app.py","worker"])}]
        manifest = {"app.py":"reviewed"}
        with patch.object(preflight,"docker",side_effect=[image,manifest,image,{"app.py":"stale"}]):
            with self.assertRaisesRegex(ValueError, "Mismatch in worker"):
                preflight.check_images(manifest)
