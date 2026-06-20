import { getUser, listUsers } from "../../packages/core-api/index";

async function main() {
  const user = getUser("42");
  const all = listUsers();
  console.log(user, all);
}

main();
