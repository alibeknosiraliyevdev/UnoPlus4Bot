// The connection to the voice chat of a room. LiveKit passes the voices on.
import type { Participant } from "livekit-client";

/** People are named by their user IDs. */
export interface CallEvents {
  /** The others who are connected. */
  onPeople(ids: number[]): void;
  /** Everyone who is speaking right now. */
  onSpeaking(ids: number[]): void;
  /** The phone plays no sound until the player touches something. */
  onBlocked(isBlocked: boolean): void;
  /** The connection was lost for good. Not called after `close`. */
  onLost(): void;
}

export interface Call {
  setMicrophone(isOn: boolean): Promise<void>;
  /** Stop or start hearing someone. */
  setMuted(userId: number, isMuted: boolean): void;
  /** Allow sound. Call it while a touch is being handled. */
  unblock(): Promise<void>;
  close(): void;
}

const idOf = (person: Participant) => Number(person.identity);

/** Connect as a listener. Loads LiveKit only now, so that others need not wait for it. */
export async function openCall(url: string, token: string, events: CallEvents): Promise<Call> {
  const { Room, RoomEvent } = await import("livekit-client");
  const room = new Room();
  const muted = new Set<number>();
  let isClosed = false;

  const showPeople = () => events.onPeople([...room.remoteParticipants.values()].map(idOf));
  room
    .on(RoomEvent.ParticipantConnected, showPeople)
    .on(RoomEvent.ParticipantDisconnected, showPeople)
    .on(RoomEvent.Reconnected, showPeople)
    .on(RoomEvent.ActiveSpeakersChanged, (people) => events.onSpeaking(people.map(idOf)))
    .on(RoomEvent.TrackPublished, (track, person) => {
      if (muted.has(idOf(person))) track.setSubscribed(false);
    })
    .on(RoomEvent.TrackSubscribed, (track) => void track.attach())
    .on(RoomEvent.TrackUnsubscribed, (track) => {
      track.detach().forEach((element) => element.remove());
    })
    .on(RoomEvent.AudioPlaybackStatusChanged, () => events.onBlocked(!room.canPlaybackAudio))
    .on(RoomEvent.Disconnected, () => {
      if (!isClosed) events.onLost();
    });

  const close = () => {
    isClosed = true;
    void room.disconnect();
  };
  try {
    await room.connect(url, token);
  } catch (error) {
    close();
    throw error;
  }
  showPeople();

  return {
    async setMicrophone(isOn) {
      await room.localParticipant.setMicrophoneEnabled(isOn);
    },
    setMuted(userId, isMuted) {
      if (isMuted) muted.add(userId);
      else muted.delete(userId);
      const person = room.remoteParticipants.get(String(userId));
      person?.trackPublications.forEach((track) => track.setSubscribed(!isMuted));
    },
    unblock: () => room.startAudio(),
    close,
  };
}
