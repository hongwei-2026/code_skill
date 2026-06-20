async function fetchUserData(userIds) {
    const results = [];
    for (var i = 0; i < userIds.length; i++) {
        const promise = new Promise((resolve, reject) => {
            setTimeout(() => {
                if (userIds[i] < 0) {
                    reject(new Error(`Invalid id: ${userIds[i]}`));
                } else {
                    resolve({ id: userIds[i], name: `User${userIds[i]}` });
                }
            }, Math.random() * 10);
        });
        promise.catch(err => console.warn('Skipping error:', err.message));
        results.push(await promise);
    }
    return results;
}
