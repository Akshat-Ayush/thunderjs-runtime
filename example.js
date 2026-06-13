function isArmstrong(num) {
    let originalNum = num;
    let digits = num.toString().length;
    let sum = 0;

    while (num > 0) {
        let digit = num % 10;
        sum += digit ** digits;
        num = Math.floor(num / 10);
    }

    return sum === originalNum;
}

console.log(isArmstrong(0)); // true