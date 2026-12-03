import Flag from "@/components/Flag";
import TeamBadge from "@/components/TeamBadge";

/** A driver (flag) or team (badge) name linking to its page. */
export default function Who({ id, name, cc, team }: { id: string; name: string; cc: string | null; team?: boolean }) {
  return team
    ? <><TeamBadge id={id} name={name} /> <a href={`/constructors/${id}/`}>{name}</a></>
    : <><Flag cc={cc} /><a href={`/drivers/${id}/`}>{name}</a></>;
}
