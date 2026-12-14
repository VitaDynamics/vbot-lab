"""Encode and read synthetic service messages locally. No client or device connection."""
from aorta import FlatbuffersActionCodec
from aorta.motion.common.ActionRequestContext import ActionRequestContextT
from aorta.motion.common.ActionRequestOperation import ActionRequestOperation
from aorta.services.locomotion.LowlevelActionMode import LowlevelActionMode
from aorta.services.locomotion.LowlevelActionRequest import LowlevelActionRequest, LowlevelActionRequestT
from aorta.services.locomotion.LowlevelActionResponse import LowlevelActionResponse, LowlevelActionResponseT
from aorta.services.locomotion.SetRunModeRequest import SetRunModeRequest, SetRunModeRequestT
from aorta.services.locomotion.VelocityLeaseIdentity import VelocityLeaseIdentityT
from aorta.services.peripheral.FillLightRequest import FillLightRequest, FillLightRequestT
from aorta.services.peripheral.FillLightResponse import FillLightResponse, FillLightResponseT
from aorta.services.vln.ControlFollowingRequest import ControlFollowingRequest, ControlFollowingRequestT
from aorta.services.vln.ControlFollowingResponse import ControlFollowingResponse, ControlFollowingResponseT


def round_trip(root, value):
    return root.GetRootAs(FlatbuffersActionCodec.serialize(value), 0)


def main():
    query = round_trip(ControlFollowingRequest, ControlFollowingRequestT(resourcesOnly=True))
    reply = round_trip(ControlFollowingResponse, ControlFollowingResponseT(resourcesReleased=True))
    print("resources_only", int(query.ResourcesOnly()), "resources_released", int(reply.ResourcesReleased()))

    light = round_trip(FillLightRequest, FillLightRequestT(
        enable=True, brightness=40, owner="demo", sequence=1, ttlMs=1000))
    result = round_trip(FillLightResponse, FillLightResponseT(effectiveBrightness=40))
    print("owner", light.Owner().decode(), "sequence", light.Sequence(), "ttl_ms", light.TtlMs(),
          "effective_brightness", result.EffectiveBrightness())

    probe = round_trip(LowlevelActionRequest, LowlevelActionRequestT(
        reqId="demo-probe", targetState=1, mode=LowlevelActionMode.CONTEXT_PROBE,
        requestContext=ActionRequestContextT(operation=ActionRequestOperation.PROBE)))
    ack = round_trip(LowlevelActionResponse, LowlevelActionResponseT(serverEpoch="demo-epoch"))
    print("operation", probe.RequestContext().Operation(), "server_epoch", ack.ServerEpoch().decode())

    # Synthetic identity for serialization only. Ordinary requests omit both fields.
    lease = VelocityLeaseIdentityT(runtime=18, generation=23)
    mode = round_trip(SetRunModeRequest, SetRunModeRequestT(motionLease=lease, leaseEpoch=42))
    print("runtime", mode.MotionLease().Runtime(), "generation", mode.MotionLease().Generation(),
          "lease_epoch", mode.LeaseEpoch())


if __name__ == "__main__":
    main()
