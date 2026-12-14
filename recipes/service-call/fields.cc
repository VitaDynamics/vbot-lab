// Synthetic service messages only. No client or device connection.
#include "control_following_generated.h"
#include "fill_light_generated.h"
#include "lowlevel_action_generated.h"
#include "set_run_mode_generated.h"
#include <iostream>

using namespace aorta::services;
namespace motion = aorta::motion::common;

// The returned view is valid until the buffer is cleared or destroyed.
template <class T>
const T *Read(flatbuffers::FlatBufferBuilder &buffer, flatbuffers::Offset<T> root) {
  buffer.Finish(root);
  return flatbuffers::GetRoot<T>(buffer.GetBufferPointer());
}

int main() {
  flatbuffers::FlatBufferBuilder request, response;
  vln::ControlFollowingRequestBuilder query(request);
  query.add_resources_only(true);
  vln::ControlFollowingResponseBuilder reply(response);
  reply.add_resources_released(true);
  std::cout << "resources_only " << Read(request, query.Finish())->resources_only()
            << " resources_released " << Read(response, reply.Finish())->resources_released() << '\n';

  request.Clear();
  response.Clear();
  const auto owner = request.CreateString("demo");
  peripheral::FillLightRequestBuilder light(request);
  light.add_enable(true);
  light.add_brightness(40);
  light.add_owner(owner);
  light.add_sequence(1);
  light.add_ttl_ms(1000);
  const auto *demand = Read(request, light.Finish());
  peripheral::FillLightResponseBuilder result(response);
  result.add_effective_brightness(40);
  std::cout << "owner " << demand->owner()->str() << " sequence " << demand->sequence()
            << " ttl_ms " << demand->ttl_ms() << " effective_brightness "
            << int(Read(response, result.Finish())->effective_brightness()) << '\n';

  request.Clear();
  response.Clear();
  const auto id = request.CreateString("demo-probe");
  const auto context = motion::CreateActionRequestContext(request, motion::ActionRequestOperation_PROBE);
  locomotion::LowlevelActionRequestBuilder probe(request);
  probe.add_req_id(id);
  probe.add_target_state(1);
  probe.add_mode(locomotion::LowlevelActionMode_CONTEXT_PROBE);
  probe.add_request_context(context);
  const auto epoch = response.CreateString("demo-epoch");
  locomotion::LowlevelActionResponseBuilder ack(response);
  ack.add_server_epoch(epoch);
  std::cout << "operation " << int(Read(request, probe.Finish())->request_context()->operation())
            << " server_epoch " << Read(response, ack.Finish())->server_epoch()->str() << '\n';

  // Synthetic identity for serialization only. Ordinary requests omit both fields.
  request.Clear();
  const locomotion::VelocityLeaseIdentity lease(18, 23);
  locomotion::SetRunModeRequestBuilder mode(request);
  mode.add_motion_lease(&lease);
  mode.add_lease_epoch(42);
  const auto *run = Read(request, mode.Finish());
  std::cout << "runtime " << run->motion_lease()->runtime()
            << " generation " << run->motion_lease()->generation()
            << " lease_epoch " << run->lease_epoch() << '\n';
}
